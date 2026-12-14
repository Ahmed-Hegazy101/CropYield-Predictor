# CropYield Predictor — Historical Improvement Ranking Patch

Prepared against:
- Repository: `Ahmed-Hegazy101/CropYield-Predictor`
- Branch: `feature/fastapi-migration`
- Base commit inspected: `72ff534b077937d8f671b72d3cf670a3925a1133`

This is an **overlay patch**, not a full repository. It does not write to GitHub.

## What this version does

The API still predicts yield for every supported crop, but it no longer ranks crops by raw predicted yield. It compares each crop to its **own historical mean for the selected Region + Crop**, then sorts by:

`((Predicted Yield - Historical Mean) / Historical Mean) * 100`

The response still includes predicted yield, historical mean, absolute difference (kg/ha), percentage difference, historical standard deviation, number of historical years, benchmark source and status.

Crops with no recorded history in the selected region are shown last. The system does not silently compare them with another region's mean. If no crop has a local benchmark, the API explains that it had to fall back to sorting by predicted yield.

## Replace files

Copy this folder's content into your project root and replace matching files:

- `backend/app/api/routes.py`
- `backend/app/core/config.py`
- `backend/app/schemas/metadata.py`
- `backend/app/schemas/prediction.py`
- `backend/app/services/model.py`
- `notebooks/Crop_Yield_Prediction.ipynb`

## Add files

- `backend/app/services/decision_support.py`
- `frontend/js/historical-ranking.js`
- `frontend/css/historical-ranking.css`
- `tests/test_decision_support.py`
- `tests/test_api.py` (updated to validate predictions by crop, independent of the new ranking order)

Then apply the two script/style additions in `INDEX_HTML_CHANGE.txt` to `frontend/index.html`.

## Notebook / artifact step

Run all cells in `notebooks/Crop_Yield_Prediction.ipynb`. It exports `yield_benchmark_lookup` inside `notebooks/artifacts/crop_yield_model.joblib` and as `notebooks/artifacts/yield_benchmark_lookup.csv`.

The API loads the benchmark from the new model artifact first, or the CSV if needed. A compatibility fallback uses `RC_HistMean` from the existing `history_lookup.csv` if the old model artifact is used. That fallback is labelled as legacy full history.

## Run and test (PowerShell, from repository root)

```powershell
python -m pytest tests/test_decision_support.py -q
python -m pytest tests/test_api.py -q
uvicorn backend.app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` and test `POST /api/predict`.

## Interpretation

This is a **relative yield-performance ranking**, not a complete agronomic suitability or profitability decision. The historical dataset ends in 2017, so the mean is a historical reference through 2017, not a current 2026 average. Percentage difference is used as the primary ranking score because raw kg/ha differences are not directly comparable across crops with very different normal yield scales.
