import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api.routes import router
from backend.app.core import config
from backend.app.services.auth import AuthError, AuthService
from backend.app.services.model import ModelLoadError, ModelRuntime, PredictionInputError


LOGGER = logging.getLogger(__name__)


def initialize_application_state(
    application: FastAPI,
    database_path: Path = config.DATABASE_PATH,
    verification_sender: Callable[[str, str], None] | None = None,
    model_runtime_factory: Callable[[], ModelRuntime] = ModelRuntime.load,
) -> None:
    auth_service = AuthService(
        database_path=database_path,
        verification_sender=verification_sender,
    )
    try:
        auth_service.initialize()
        application.state.model_runtime = model_runtime_factory()
        application.state.auth_service = auth_service
    except (ModelLoadError, RuntimeError) as exc:
        raise RuntimeError(f"Crop yield application startup failed: {exc}") from exc


def create_app(
    database_path: Path = config.DATABASE_PATH,
    verification_sender: Callable[[str, str], None] | None = None,
    model_runtime_factory: Callable[[], ModelRuntime] = ModelRuntime.load,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        initialize_application_state(
            application,
            database_path=database_path,
            verification_sender=verification_sender,
            model_runtime_factory=model_runtime_factory,
        )
        yield
        application.state.model_runtime = None
        application.state.auth_service = None

    application = FastAPI(
        title="Crop Yield Predictor API",
        description="Authenticated crop-yield estimates from the saved LightGBM artifact.",
        version="1.0.0",
        lifespan=lifespan,
    )
    application.include_router(router)

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"field": ".".join(str(part) for part in error["loc"]), "message": error["msg"]}
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed.",
                    "details": errors,
                }
            },
        )

    @application.exception_handler(AuthError)
    async def auth_error_handler(_request: Request, exc: AuthError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": str(exc)}},
        )

    @application.exception_handler(PredictionInputError)
    async def prediction_input_error_handler(_request: Request, exc: PredictionInputError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "invalid_prediction_input", "message": str(exc)}},
        )

    @application.exception_handler(Exception)
    async def internal_error_handler(_request: Request, exc: Exception) -> JSONResponse:
        LOGGER.exception("Unhandled request error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "The request could not be completed."}},
        )

    if config.FRONTEND_PATH.is_dir():
        application.mount("/", StaticFiles(directory=config.FRONTEND_PATH, html=True), name="frontend")
    return application


app = create_app()
