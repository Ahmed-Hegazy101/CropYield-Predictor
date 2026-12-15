# CropYield Predictor

## Overview

This project serves the saved LightGBM crop-yield model through a FastAPI backend and a responsive, dependency-free web frontend. The backend reads the existing model and data files in `notebooks/`; it does not copy or retrain them.

The API returns a ranked estimate for all crops supported by the saved model. The target is `Yield`, in `kg/ha`. Crop season and historical-yield features are derived using the same inference logic as the training notebook.

## Architecture

- `backend/app/main.py` loads the model once during application startup and serves the frontend.
- `backend/app/api/routes.py` defines health, metadata, and prediction endpoints.
- `backend/app/services/model.py` loads the saved artifact, region defaults, history lookup, metrics, and dataset ranges, then prepares model inputs and ranks crop predictions.
- `frontend/` contains the HTML, CSS, and vanilla JavaScript interface.
- `tests/fixtures/baseline.json` contains ten scenarios with notebook-generated predictions for all 21 crops.
- The original `app.py` Streamlit file remains in the repository.

The source files stay at these paths:

- `notebooks/artifacts/crop_yield_model.joblib`
- `notebooks/artifacts/region_defaults.csv`
- `notebooks/artifacts/history_lookup.csv`
- `notebooks/artifacts/model_metrics.json`
- `notebooks/data/crop_yield_dataset.csv`

## Run on Windows (PowerShell)

From the project root:

```powershell
python -m venv .venv-fastapi
.\.venv-fastapi\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
uvicorn backend.app.main:app --reload
```

Open the app at [http://127.0.0.1:8000](http://127.0.0.1:8000). Interactive API documentation is at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Run on macOS or Linux

From the project root:

```bash
python3 -m venv .venv-fastapi
source .venv-fastapi/bin/activate
python -m pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload
```

Open `http://127.0.0.1:8000` for the app and `http://127.0.0.1:8000/docs` for API documentation.

## Deploy on PythonAnywhere

The primary dashboard is the FastAPI app; `app.py` is a legacy Streamlit version. PythonAnywhere web apps use WSGI, so this repository includes `pythonanywhere_wsgi.py`, which adapts FastAPI through `a2wsgi` and initializes the model/database because a WSGI server does not run ASGI lifespan events.

PythonAnywhere currently documents Python versions through 3.13. Create the web app and virtual environment with the same available version (3.13 is recommended):

1. In a PythonAnywhere Bash console, clone the `deploy/pythonanywhere` branch and install the backend dependencies:

   ```bash
   git clone --branch deploy/pythonanywhere-resend https://github.com/Ahmed-Hegazy101/CropYield-Predictor.git
   cd CropYield-Predictor
   mkvirtualenv crop-yield-venv --python=/usr/local/bin/python3.13
   python -m pip install -r backend/requirements.txt
   mkdir -p ~/.local/share/cropyield
   ```

   If `/usr/local/bin/python3.13` is not present in your account's system image, use the Python 3.13 executable shown in PythonAnywhere's Python versions documentation.

2. In the **Web** tab, add a **Manual Configuration** web app using the same Python version. Set its virtualenv to `crop-yield-venv`.

3. Configure email before importing the application in the WSGI file. PythonAnywhere Free routes external web requests through an allowlist proxy, so direct SMTP connections are refused. For Free accounts, use an HTTPS email API such as Resend (its `api.resend.com` endpoint is allowlisted). Verify your sending domain in Resend and create a sending-only API key. Keep the API key in a private file outside the repository with owner-only permissions; do not paste it into Git or chat.

   ```python
   import os
   import sys
   from pathlib import Path

   project_home = "/home/USERNAME/CropYield-Predictor"
   if project_home not in sys.path:
       sys.path.insert(0, project_home)

   os.environ["APP_ENV"] = "production"
   os.environ["APP_SECRET"] = "replace-with-a-long-random-secret"
   os.environ["CROPYIELD_DATABASE_PATH"] = (
       "/home/USERNAME/.local/share/cropyield/crop_yield.sqlite3"
   )
   os.environ["RESEND_API_KEY"] = Path(
       "/home/USERNAME/.cropyield_resend_api_key"
   ).read_text(encoding="utf-8").strip()
   os.environ["SMTP_SENDER"] = "CropYield <verified-sender@example.com>"

   from pythonanywhere_wsgi import application
   ```

   In a Bash console, create the private API-key file with a hidden prompt:

   ```bash
   python -c 'from getpass import getpass; from pathlib import Path; p = Path.home() / ".cropyield_resend_api_key"; p.write_text(getpass("Resend API key: "), encoding="utf-8"); p.chmod(0o600); print("API key saved privately")'
   ```

   Keep the WSGI configuration and credentials out of Git; do not upload the local `.env` file. The sender address must belong to a domain verified by Resend. Paid PythonAnywhere accounts can continue to use the SMTP settings (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_SENDER`, and `SMTP_USE_SSL`) instead.

4. In the Web tab, set the **Source code** and **Working directory** to `/home/USERNAME/CropYield-Predictor`, select the virtualenv, and reload the web app.

5. Check `https://USERNAME.pythonanywhere.com/api/health`. A successful startup returns `{"status":"ok","model_loaded":true}`. Then check `/` and complete a signup/verification, login, prediction, and history flow. If startup fails, inspect the Web tab's error log; missing model files, a bad virtualenv, missing production `APP_SECRET`, or email provider configuration are common causes.

The SQLite database is deliberately placed outside the cloned repository so it remains writable and is not mixed with Git updates. Signup and password-reset email require either a working email API key or working SMTP settings. Billing in this codebase is demo-only and does not collect payments.

For updates, pull `deploy/pythonanywhere-resend` in the Bash console, reinstall backend requirements if they changed, and reload the web app. See PythonAnywhere's [Python version](https://help.pythonanywhere.com/pages/PythonVersions/), [virtualenv](https://help.pythonanywhere.com/pages/VirtualEnvForWebsites/), and [manual web app configuration](https://help.pythonanywhere.com/pages/Flask/) guides.

## API

- `GET /api/health` reports whether the model loaded.
- `GET /api/metadata` returns model-backed categories, region defaults, fields, observed dataset ranges, and target unit.
- `POST /api/predict` predicts all model-supported crops for a region and optional scenario overrides.

Example request using the selected region's stored defaults:

```json
{
  "region": "24 Parganas, West Bengal"
}
```

Example response excerpt from the baseline fixture (the API returns all 21 rankings):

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

Scenario overrides are optional. Accepted keys are `temperature`, `rainfall`, `humidity`, `soil_type`, `ph`, `nitrogen`, `phosphorus`, `potassium`, `fertilizer`, and `pesticide`. Numeric ranges are checked against the observed dataset values. Unknown fields, non-finite numbers, unsupported categories, and out-of-range values are rejected.

In the dashboard, use **Compare field conditions** to save the current inputs, change one or more conditions, and save another scenario. Compare two to four scenarios to see each scenario's recommended crop and a side-by-side yield table for every supported crop. Each scenario is recorded as a separate prediction in your private history.

## Tests

Activate the environment with the backend dependencies installed, then run:

```powershell
python -m pytest tests/test_api.py -q
```

The tests cover health, metadata, static frontend serving, valid and invalid requests, and prediction comparisons for every saved baseline case.

## Legacy Streamlit app

The original `app.py` remains available and was not moved or edited. Its current form options and prediction inputs predate the model artifact now treated as authoritative; use the FastAPI app for the model-backed workflow.
