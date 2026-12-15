# System Architecture

## 1. Overview

The current web application is implemented as one FastAPI application that serves both the JSON API and the static frontend. The frontend communicates with the backend through same-origin HTTP requests under `/api`. The backend loads the saved LightGBM artifact and supporting data once during application startup.

```text
User / Browser
      |
      v
HTML + CSS + Vanilla JavaScript (frontend/)
      |
      | HTTP / JSON, /api/*
      v
FastAPI application (backend/app/main.py)
      |
      +--> API routes (backend/app/api/routes.py)
      |       +--> Authentication service
      |       +--> Prediction service / ModelRuntime
      |       +--> Prediction history and billing-demo operations
      |
      +--> SQLite database
      |       +--> users
      |       +--> sessions
      |       +--> predictions
      |
      +--> Saved model and data files (notebooks/)
              +--> LightGBM model artifact
              +--> Region defaults
              +--> Historical lookup
              +--> Model metrics
              +--> Source dataset (used for numeric ranges)
```

## 2. Application startup

`backend/app/main.py` creates the FastAPI application and defines its lifespan. During startup it:

1. Creates the authentication service.
2. Initializes the SQLite database schema.
3. Loads the model runtime using `ModelRuntime.load()`.
4. Stores the runtime and authentication service on `application.state` for request handlers.

If required model files are missing or incompatible, startup fails with a model initialization error. The model is loaded once per application process rather than once per prediction request.

The frontend directory is mounted at `/` when it exists, allowing the same FastAPI process to serve the web interface and API.

## 3. Backend modules

### API layer

`backend/app/api/routes.py` defines routes for health checks, model metadata, predictions, account operations, history, and billing-demo operations. Protected routes use the current-user dependency, which reads the session cookie and asks the authentication service to validate it.

### Schema layer

`backend/app/schemas/` contains Pydantic models for request validation and response structure. Prediction requests reject unknown fields, and numeric prediction inputs reject non-finite values.

### Model service

`backend/app/services/model.py` implements `ModelRuntime`:

- Loads the serialized model artifact and supporting CSV/JSON files.
- Checks that the model's feature order matches the artifact metadata.
- Builds region defaults and historical lookup dictionaries.
- Reads the dataset to calculate observed numeric feature ranges.
- Resolves user overrides on top of the selected region defaults.
- Builds one model input row for each supported crop, including season and historical features.
- Runs the model, clamps negative output values to zero, and sorts crop predictions in descending order.

The first item in the sorted ranking becomes `recommended_crop` and its value becomes `predicted_yield`.

### Authentication and persistence

`backend/app/services/auth.py` handles account registration, email verification, login, password reset, sessions, prediction recording, user history, and the demo subscription flow. `backend/app/services/database.py` creates and accesses the SQLite database.

The database stores users, hashed session tokens, and each user's prediction inputs/results. Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes; session tokens are stored as SHA-256 hashes. The browser receives the session token in an HTTP-only cookie.

## 4. Frontend

The `frontend/` directory contains the browser interface. JavaScript calls the same-origin API through `frontend/js/api.js`; the application logic reads metadata to construct the prediction form, submits prediction requests, renders rankings, manages scenario comparisons, and loads the signed-in user's history.

The comparison interface supports two to four distinct scenarios. Each scenario is submitted as a prediction request and is recorded in the user's history.

## 5. Prediction data flow

1. The user signs in and selects a region.
2. The frontend requests `/api/metadata` to obtain supported regions, crop options, region defaults, input fields, and model metrics.
3. The user keeps the region defaults or overrides supported inputs.
4. The frontend sends `POST /api/predict` with the region and optional overrides.
5. The backend validates the request and confirms that the region, soil category, and numeric values are supported.
6. The model service prepares an input row for every supported crop, including derived season and historical features.
7. LightGBM predicts yield for each crop. The backend sorts the results and returns the recommended crop and full ranking.
8. The authentication service records the inputs and result for the current user.
9. The frontend displays the recommendation and crop ranking.

## 6. Model and source files

The FastAPI runtime expects these files:

| File | Purpose |
|---|---|
| `notebooks/artifacts/crop_yield_model.joblib` | Saved model and inference metadata |
| `notebooks/artifacts/region_defaults.csv` | Default input values by region |
| `notebooks/artifacts/history_lookup.csv` | Historical crop/region feature lookup |
| `notebooks/artifacts/model_metrics.json` | Model metrics exposed through metadata |
| `notebooks/data/crop_yield_dataset.csv` | Source dataset used to derive observed numeric ranges |

The application consumes these files; model training is not performed during API startup or prediction requests.

## 7. Error handling and validation

- Pydantic request validation errors are returned as HTTP 422 with an error code of `validation_error`.
- Unsupported prediction inputs are returned as HTTP 422 with `invalid_prediction_input`.
- Authentication errors use the status code attached to the authentication error (for example, 401 for missing/expired sessions and 403 for an unverified account attempting to sign in).
- Unexpected errors are logged by the backend and returned as a generic HTTP 500 response.

## 8. Deployment considerations

- Run the ASGI application with Uvicorn or a production ASGI process manager.
- Set `APP_ENV=production` and provide a strong `APP_SECRET` that is not committed to source control.
- Configure SMTP (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_SENDER`, and `SMTP_USE_SSL`) so verification and reset codes can be delivered by email.
- Use HTTPS in production. The session cookie is configured as `Secure` when `APP_ENV=production`.
- Persist and back up the SQLite database and all required model/data artifacts.
- Confirm the frontend and required `notebooks/` files are included in the deployment package.
- The current database implementation is SQLite; a move to another database would require an intentional implementation/configuration change, not just an environment-variable update.
