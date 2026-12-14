from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Query, Request, Response

from backend.app.core import config
from backend.app.schemas.accounts import (
    AuthResponse,
    DemoUpgradeRequest,
    LoginRequest,
    PasswordResetCompleteRequest,
    PasswordResetRequest,
    ResendVerificationRequest,
    SignupRequest,
    VerifyEmailRequest,
)
from backend.app.schemas.metadata import MetadataResponse
from backend.app.schemas.prediction import PredictionRequest, PredictionResponse


router = APIRouter(prefix="/api")
auth_router = APIRouter(prefix="/auth")
billing_router = APIRouter(prefix="/billing")


def current_user(request: Request) -> dict:
    token = request.cookies.get(config.SESSION_COOKIE_NAME)
    return request.app.state.auth_service.get_current_user(token)


def _set_session(response: Response, token: str) -> None:
    response.set_cookie(
        key=config.SESSION_COOKIE_NAME,
        value=token,
        max_age=config.SESSION_TTL_HOURS * 60 * 60,
        httponly=True,
        secure=config.APP_ENV == "production",
        samesite="lax",
        path="/",
    )


@router.get("/health")
def health(request: Request) -> dict[str, object]:
    return {"status": "ok", "model_loaded": request.app.state.model_runtime is not None}


@router.get("/metadata", response_model=MetadataResponse)
def metadata(
    request: Request,
    _user: Annotated[dict, Depends(current_user)],
) -> dict:
    return request.app.state.model_runtime.metadata()


@router.post("/predict", response_model=PredictionResponse)
def predict(
    payload: PredictionRequest,
    request: Request,
    user: Annotated[dict, Depends(current_user)],
) -> dict:
    # The service returns all crops ranked by relative improvement over their
    # own same-region historical mean; the complete ranking is saved to history.
    return request.app.state.auth_service.predict_and_record(
        user["id"],
        request.app.state.model_runtime,
        payload.region,
        payload.inputs.model_dump(),
    )


@auth_router.post("/signup", status_code=201)
def signup(payload: SignupRequest, request: Request) -> dict:
    return request.app.state.auth_service.signup(
        payload.full_name, payload.email, payload.password
    )


@auth_router.post("/verify-email", response_model=AuthResponse)
def verify_email(payload: VerifyEmailRequest, request: Request, response: Response) -> dict:
    user, token = request.app.state.auth_service.verify_email(payload.email, payload.code)
    _set_session(response, token)
    return {"user": user, "quota": request.app.state.auth_service.quota(user["id"])}


@auth_router.post("/resend-verification")
def resend_verification(payload: ResendVerificationRequest, request: Request) -> dict:
    return request.app.state.auth_service.resend_verification(payload.email)


@auth_router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, request: Request) -> dict:
    return request.app.state.auth_service.request_password_reset(payload.email)


@auth_router.post("/password-reset/complete")
def complete_password_reset(payload: PasswordResetCompleteRequest, request: Request) -> dict:
    return request.app.state.auth_service.reset_password(
        payload.email, payload.code, payload.new_password
    )


@auth_router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, response: Response) -> dict:
    user, token = request.app.state.auth_service.login(payload.email, payload.password)
    _set_session(response, token)
    return {"user": user, "quota": request.app.state.auth_service.quota(user["id"])}


@auth_router.get("/me", response_model=AuthResponse)
def me(request: Request, user: Annotated[dict, Depends(current_user)]) -> dict:
    return {"user": user, "quota": request.app.state.auth_service.quota(user["id"])}


@auth_router.post("/logout")
def logout(
    request: Request,
    response: Response,
    _user: Annotated[dict, Depends(current_user)],
) -> dict:
    token = request.cookies.get(config.SESSION_COOKIE_NAME)
    request.app.state.auth_service.logout(token)
    response.delete_cookie(
        key=config.SESSION_COOKIE_NAME,
        httponly=True,
        secure=config.APP_ENV == "production",
        samesite="lax",
        path="/",
    )
    return {"message": "You have been signed out."}


@router.get("/history")
def history(
    request: Request,
    user: Annotated[dict, Depends(current_user)],
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict:
    return request.app.state.auth_service.history(user["id"], limit, offset)


@billing_router.get("/status")
def billing_status(
    request: Request,
    user: Annotated[dict, Depends(current_user)],
) -> dict:
    return request.app.state.auth_service.subscription(user["id"])


@billing_router.post("/demo-upgrade")
def demo_upgrade(
    payload: DemoUpgradeRequest,
    request: Request,
    user: Annotated[dict, Depends(current_user)],
) -> dict:
    return request.app.state.auth_service.activate_demo_plan(
        user["id"], payload.payment_method
    )


router.include_router(auth_router)
router.include_router(billing_router)
