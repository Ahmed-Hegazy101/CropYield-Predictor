# Crop Yield Prediction — Project Guide

## Project overview

This project predicts crop yield using historical country/crop data and environmental information. It combines a trained scikit-learn machine-learning pipeline with a Streamlit web interface.

The user enters:

- Country or area
- Crop name
- Average annual rainfall in millimetres
- Pesticide usage in tonnes
- Average temperature in degrees Celsius

The application predicts the yield in **hg/ha** and also converts it to **tonnes/ha**.

## Model

The project uses an Extra Trees regression model inside a preprocessing pipeline.

Model files:

- `artifacts/crop_yield_model.joblib` — fitted model pipeline
- `artifacts/model_metadata.json` — model settings and evaluation information
- `Crop_Yield_Prediction.ipynb` — data processing, training, evaluation, and export notebook

The saved model has the following input features:

- `Area`
- `Item`
- `average_rain_fall_mm_per_year`
- `pesticides_tonnes`
- `avg_temp`

Evaluation summary:

- Validation R²: approximately `0.920`
- Test R²: approximately `0.910`
- Test MAE: approximately `13,760 hg/ha`

The model predicts in `hg/ha`. To convert to tonnes/ha:

```text
tonnes/ha = hg/ha ÷ 10,000
```

## Project structure

```text
Crop_Yield_Streamlit/
├── streamlit_app.py                 # Streamlit web application
├── Crop_Yield_Prediction.ipynb      # Model training and export notebook
├── requirements.txt                 # Python dependencies
├── README.md                        # Short quick-start documentation
├── PROJECT_README.md                # Detailed project guide
├── data/                            # Source CSV datasets
└── artifacts/
    ├── crop_yield_model.joblib      # Trained model pipeline
    ├── model_metadata.json          # Training and evaluation metadata
    └── README.txt
```

## Requirements

- Windows, macOS, or Linux
- Python 3.9 or newer is recommended
- Internet access for installing Python packages

## Run locally on Windows

Open PowerShell in the project folder, then run:

```powershell
# Create a virtual environment
python -m venv .venv

# Activate the virtual environment
.\.venv\Scripts\Activate.ps1

# Install dependencies
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# Start the application
streamlit run streamlit_app.py
```

If PowerShell blocks virtual environment activation, run this command first:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Streamlit will print a local URL, normally:

```text
http://localhost:8501
```

## Run from Command Prompt

```bat
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Using the application

1. Open the Streamlit page in a browser.
2. Enter an area or country name.
3. Enter a crop name.
4. Provide rainfall, pesticide usage, and average temperature.
5. Select **Predict crop yield**.
6. Review the predicted yield in hg/ha and tonnes/ha.

Area and crop values should match categories seen during training. Predictions may be unreliable for unseen or incorrectly spelled country/crop names.

## Retrain or export the model

1. Open `Crop_Yield_Prediction.ipynb` in VS Code or Jupyter.
2. Make sure the CSV files in the `data/` folder are available.
3. Run all notebook cells from top to bottom.
4. Confirm that the notebook creates:
   - `artifacts/crop_yield_model.joblib`
   - `artifacts/model_metadata.json`

The notebook's export cell saves the complete fitted pipeline, including preprocessing. Copy or keep both generated artifacts in the `artifacts/` folder so Streamlit can load the model.

## Model limitations

- The dataset is historical country/crop-level data, not farm-level survey data.
- The model does not accept or use the year as an input.
- It does not provide agronomy, fertilizer, pesticide, or financial recommendations.
- Results for unseen area or crop categories may be inaccurate.
- Weather, soil, irrigation, pests, and local farming practices are not all represented.
- Joblib files should be loaded only from trusted sources because deserializing untrusted artifacts can execute code.

## Troubleshooting

### The app says that the model artifact was not found

Verify that this file exists:

```text
artifacts/crop_yield_model.joblib
```

Run the export section in `Crop_Yield_Prediction.ipynb` if the file is missing.

### Prediction fails

- Check that the Area and Crop values are valid training categories.
- Re-run the notebook to generate a model compatible with the current application.
- Confirm that all dependencies are installed.

### Streamlit is not recognized

Activate the virtual environment and run:

```powershell
python -m pip install streamlit
```


