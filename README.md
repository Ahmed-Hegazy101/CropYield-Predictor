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
