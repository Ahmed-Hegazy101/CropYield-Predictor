# API Documentation

## Base URL

Local development: `http://127.0.0.1:8000`

All application API routes use the `/api` prefix. Interactive OpenAPI/Swagger documentation is available at `/docs` while the application is running.

## Authentication

Protected endpoints require the session cookie named `crop_session`, set by successful email verification or login. The cookie is HTTP-only, uses `SameSite=Lax`, and is marked Secure when `APP_ENV=production`.

## Common response errors

| HTTP status | Error code / meaning | Description |
|---|---|---|
| 400 | Authentication/business error | Invalid or expired verification/reset code or another rejected operation. |
| 401 | `authentication_required` | Missing or expired session. |
| 403 | `email_not_verified` | The account must be verified before sign-in. |
| 409 | `email_registered` | An account already exists for the email. |
| 422 | `validation_error` | Request schema validation failed. |
| 422 | `invalid_prediction_input` | Unsupported region, soil category, field, or numeric range. |
| 429 | Rate/attempt limit | For example, resend too soon or verification attempts locked. |
| 500 | `internal_error` | Unexpected server error. |

Error responses generally use this structure:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed.",
    "details": [
      {"field": "body.region", "message": "Field required"}
    ]
  }
}
```

The `details` array is included for request validation errors; other errors may return only `code` and `message`.

## Model and prediction endpoints

### `GET /api/health`

Reports whether the API is running and whether the model runtime was loaded. No user session is required.

Example response:

```json
{"status":"ok","model_loaded":true}
```

### `GET /api/metadata`

Requires authentication. Returns the model target and unit, supported crop and region options, region-specific default inputs, input-field metadata (including numeric limits or select options), and model metrics.

Important response properties:

- `target`: model target name (currently `Yield`).
- `target_unit`: currently `kg/ha`.
- `crop_options`: crop categories supported by the saved model.
- `region_options`: region categories supported by the saved model.
- `region_defaults`: default inputs keyed by region.
- `input_fields`: form field definitions, including `minimum`, `maximum`, or `options` as applicable.
- `model_metrics`: metrics loaded from the saved metrics JSON file.

### `POST /api/predict`

Requires authentication. Predicts yield for all crops supported by the saved model for the selected region and optional input overrides. The request's `inputs` object may be omitted; when omitted, the selected region's stored defaults are used.

Request example:

```json
{
  "region": "24 Parganas, West Bengal",
  "inputs": {
    "temperature": 25.96,
    "rainfall": 2710.2,
    "humidity": 75.9,
    "soil_type": "Aridisols",
    "ph": 8.0,
    "nitrogen": 57.65
  }
}
```

The example illustrates the request shape; use values and category names returned by `GET /api/metadata` for the active model artifact. Supported optional keys are `temperature`, `rainfall`, `humidity`, `soil_type`, `ph`, `nitrogen`, `phosphorus`, `potassium`, `fertilizer`, and `pesticide`. Unknown keys and non-finite numeric values are rejected. Numeric values must be within the ranges derived from the dataset.

Response shape:

```json
{
  "region": "24 Parganas, West Bengal",
  "recommended_crop": "Sugarcane",
  "predicted_yield": 7950.0420443091925,
  "unit": "kg/ha",
  "rankings": [
    {"crop": "Sugarcane", "predicted_yield": 7950.0420443091925, "unit": "kg/ha"},
    {"crop": "Rice", "predicted_yield": 2919.096244318761, "unit": "kg/ha"}
  ]
}
```

The actual `rankings` array contains all crop options supported by the model and is sorted from highest to lowest predicted yield. The response values above are an illustrative excerpt from the repository README baseline example.

## Account endpoints

### `POST /api/auth/signup`

Creates an account and sends (or locally logs in development) a six-digit email verification code. Returns HTTP 201.

Request:

```json
{
  "full_name": "Example User",
  "email": "user@example.com",
  "password": "StrongPassword123",
  "confirm_password": "StrongPassword123",
  "terms_accepted": true
}
```

The full name must contain at least two characters after whitespace normalization. Password length is 8–128 characters, confirmation must match, and terms must be accepted.

### `POST /api/auth/verify-email`

Verifies the email address. On success, sets the session cookie and returns the user and quota information.

```json
{"email":"user@example.com","code":"123456"}
```

The code must contain six digits. Use the actual code delivered by the application.

### `POST /api/auth/resend-verification`

Requests another verification code.

```json
{"email":"user@example.com"}
```

### `POST /api/auth/login`

Signs in a verified account, sets the session cookie, and returns user and quota information.

```json
{"email":"user@example.com","password":"StrongPassword123"}
```

### `GET /api/auth/me`

Requires authentication. Returns the current user and quota information.

### `POST /api/auth/logout`

Requires authentication. Invalidates the current session and deletes the session cookie.

### `POST /api/auth/password-reset/request`

Requests a password-reset code for a verified account.

```json
{"email":"user@example.com"}
```

The response is intentionally generic so the endpoint does not reveal whether an account exists.

### `POST /api/auth/password-reset/complete`

Completes a password reset using the email, six-digit code, and new password.

```json
{
  "email":"user@example.com",
  "code":"123456",
  "new_password":"NewStrongPassword123"
}
```

## History endpoint

### `GET /api/history`

Requires authentication. Returns only the current user's saved predictions.

Query parameters:

- `limit`: number of records, default `50`, minimum `1`, maximum `100`.
- `offset`: number of records to skip, default `0`, minimum `0`.

Example: `GET /api/history?limit=20&offset=0`

The response contains `items`, `total`, `limit`, and `offset`. Each item includes its identifier, region, resolved inputs, prediction result, and creation timestamp.

## Billing demo endpoints

### `GET /api/billing/status`

Requires authentication. Returns the current subscription information.

### `POST /api/billing/demo-upgrade`

Requires authentication. Activates the application's demo upgrade flow; it is not a live payment collection endpoint.

```json
{"payment_method":"mobile_wallet_demo"}
```

The accepted demo values are `card_demo` and `mobile_wallet_demo`. The current test suite verifies that the demo flow does not collect a real payment.

## Validation rules

- Request models reject unknown properties (`extra=forbid`).
- Region must be a non-empty supported category.
- Soil type must be one of the saved model's supported categories.
- Numeric inputs must be finite and within the observed minimum/maximum values calculated from the dataset.
- The backend derives crop season and historical features; clients do not submit those model-internal fields.
