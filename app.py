import streamlit as st
import pandas as pd
import joblib
from pathlib import Path

st.set_page_config(
    page_title="CropYield Predictor | ML Decision Support",
    page_icon="🌱",
    layout="wide"
)

st.markdown("""
<style>
    .main-header { text-align: center; padding: 10px 0 25px 0; }
    .sub-tag { color: #156E3B; font-weight: 700; font-size: 13px; letter-spacing: 1px; }
    .best-card {
        background-color: #F2F7F4;
        padding: 20px;
        border-radius: 12px;
        border: 1px solid #C8DFD1;
    }
    .limitation-box {
        background-color: #F4F6F5;
        padding: 14px;
        border-radius: 10px;
        font-size: 13px;
        color: #4A5550;
        border-left: 4px solid #156E3B;
        margin-top: 14px;
    }
</style>
""", unsafe_allow_html=True)

# Find the exported model whether it is beside app.py or nested in
# notebook/artifact, notebooks/artifacts, artifact, or artifacts folders.
APP_DIR = Path(__file__).resolve().parent
MODEL_FILENAMES = (
    "crop_yield_prediction_pipeline.joblib",
    "crop_yield_model.joblib",
)
MODEL_CANDIDATES = []
for root in (APP_DIR, APP_DIR.parent):
    for folder in ("artifact", "artifacts", "notebook/artifact", "notebook/artifacts",
                   "notebooks/artifact", "notebooks/artifacts"):
        for filename in MODEL_FILENAMES:
            MODEL_CANDIDATES.append(root / folder / filename)
    for filename in MODEL_FILENAMES:
        MODEL_CANDIDATES.append(root / filename)

@st.cache_resource
def load_model():
    model_path = next((path for path in MODEL_CANDIDATES if path.is_file()), None)
    # Fallback: search subfolders of the app directory and its parent.
    if model_path is None:
        for root in (APP_DIR, APP_DIR.parent):
            for filename in MODEL_FILENAMES:
                matches = root.glob(f"**/{filename}")
                model_path = next((candidate for candidate in matches if candidate.is_file()), None)
                if model_path is not None:
                    break
            if model_path is not None:
                break
    if model_path is None:
        return None, None, None

    artifact = joblib.load(model_path)
    if isinstance(artifact, dict) and "model" in artifact:
        trained_model = artifact["model"]
        feature_columns = artifact.get("features")
        target_unit = artifact.get("target_unit", "hg/ha")
    else:
        trained_model = artifact
        feature_columns = None
        target_unit = "hg/ha"

    return trained_model, feature_columns, target_unit

model, MODEL_FEATURES, TARGET_UNIT = load_model()
is_real_model = model is not None


ITEMS = [
    "Cassava", "Maize", "Plantains and others", "Potatoes", "Rice, paddy",
    "Sorghum", "Soybeans", "Sweet potatoes", "Wheat", "Yams"
]
AREAS = ['Albania', 'Algeria', 'Angola', 'Argentina', 'Armenia', 'Australia', 'Austria', 'Azerbaijan', 'Bahamas',
          'Bahrain', 'Bangladesh', 'Belarus', 'Belgium', 'Botswana', 'Brazil', 'Bulgaria', 'Burkina Faso', 'Burundi', 'Cameroon', 'Canada', 'Central African Republic',
            'Chile', 'Colombia', 'Croatia', 'Denmark', 'Dominican Republic', 'Ecuador', 'Egypt', 'El Salvador', 'Eritrea', 'Estonia', 'Finland', 'France', 'Germany', 'Ghana',
              'Greece', 'Guatemala', 'Guinea', 'Guyana', 'Haiti', 'Honduras', 'Hungary', 'India', 'Indonesia', 'Iraq', 'Ireland', 'Italy', 'Jamaica', 'Japan', 'Kazakhstan',
                'Kenya', 'Latvia', 'Lebanon', 'Lesotho', 'Libya', 'Lithuania', 'Madagascar', 'Malawi', 'Malaysia', 'Mali', 'Mauritania', 'Mauritius', 'Mexico', 'Montenegro',
                  'Morocco', 'Mozambique', 'Namibia', 'Nepal', 'Netherlands', 'New Zealand', 'Nicaragua', 'Niger', 'Norway', 'Pakistan', 'Papua New Guinea', 'Peru', 'Poland',
                    'Portugal', 'Qatar', 'Romania', 'Rwanda', 'Saudi Arabia', 'Senegal', 'Slovenia', 'South Africa', 'Spain', 'Sri Lanka', 'Sudan','Suriname', 'Sweden',
                    'Switzerland', 'Tajikistan', 'Thailand', 'Tunisia', 'Turkey', 'Uganda', 'Ukraine', 'United Kingdom', 'Uruguay', 'Zambia', 'Zimbabwe']


# internally so users do not need to enter it in the app.
REFERENCE_YEAR = 2013

def predict_yield(item, area, avg_temp, pesticides_tonnes, rainfall):
    if not is_real_model:
        raise RuntimeError("The trained model artifact was not found. No preview/fake predictions are generated.")

    input_values = {
        "Area": area,
        "Item": item,
        "Year": REFERENCE_YEAR,
        "average_rain_fall_mm_per_year": rainfall,
        "pesticides_tonnes": pesticides_tonnes,
        "avg_temp": avg_temp,
    }
    # Match the exact feature order saved with the trained notebook pipeline.
    input_columns = MODEL_FEATURES or list(input_values.keys())
    missing = [column for column in input_columns if column not in input_values]
    if missing:
        raise ValueError(f"The model requires input features that this app does not provide: {missing}")

    input_df = pd.DataFrame([{column: input_values[column] for column in input_columns}])
    return float(model.predict(input_df)[0])

st.markdown("""
<div class="main-header">
    <div class="sub-tag">— INTELLIGENT AGRICULTURAL PLANNING</div>
    <h1 style="margin:6px 0;">Crop Yield Prediction</h1>
    <p style="color:#5A6560;">Enter region, crop, climate, and pesticide inputs to predict expected yield and compare candidate crops.</p>
</div>
""", unsafe_allow_html=True)

if not is_real_model:
    st.error(
        "Trained model file not found. The notebook must first export "
        "`crop_yield_prediction_pipeline.joblib`. The app searched beside app.py "
        "and inside nested artifact/artifacts and notebook/notebooks folders. "
        "Check the filename and folder location."
    )

left_col, right_col = st.columns([1.05, 1.15], gap="large")

with left_col:
    st.markdown("#### 🌱 Field & Climate Inputs")
    with st.form("yield_form"):
        selected_item = st.selectbox("Crop (Item)", ITEMS)
        area = st.selectbox("Area / Region", AREAS)

        c1, c2 = st.columns(2)
        with c1:
            avg_temp = st.number_input("Average Temperature (°C)", min_value=-15.0, max_value=55.0, value=22.0, step=0.5)
            pesticides = st.number_input("Pesticides (tonnes)", min_value=0.0, max_value=500000.0, value=1200.0, step=50.0)
        with c2:
            rainfall = st.number_input("Average Rainfall (mm/year)", min_value=0.0, max_value=5000.0, value=850.0, step=10.0)

        submitted = st.form_submit_button("Predict & Compare Crops →", type="primary", use_container_width=True)

with right_col:
    st.markdown("#### ✨ Yield Prediction & Crop Comparison")

    errors = []
    if is_real_model:
        if avg_temp < -5 or avg_temp > 50:
            errors.append("Average temperature is outside a realistic agricultural range (-5°C to 50°C).")
        if rainfall == 0 and selected_item in ["Rice, paddy", "Maize"]:
            errors.append(f"Warning: 0 mm rainfall is critical for {selected_item} without supplemental irrigation.")

    if not is_real_model:
        st.info("Load the trained model artifact to enable crop ranking.")
    elif errors:
        for e in errors:
            st.error(e)
    elif submitted:
        rows = []
        for crop_name in ITEMS:
            val = predict_yield(crop_name, area, avg_temp, pesticides, rainfall)
            rows.append({"Item": crop_name, "Predicted Yield": val})

        df_res = pd.DataFrame(rows).sort_values(by="Predicted Yield", ascending=False).reset_index(drop=True)
        top_item = df_res.iloc[0]["Item"]
        top_yield = df_res.iloc[0]["Predicted Yield"]
        chosen_yield = df_res[df_res["Item"] == selected_item]["Predicted Yield"].values[0]

        st.markdown(f"""
        <div class="best-card">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <div>
                    <span style="color:#156E3B; font-size:12px; font-weight:700;">TOP PERFORMING CROP</span>
                    <h2 style="margin:4px 0; color:#156E3B;">🌾 {top_item}</h2>
                </div>
                <div style="text-align:right;">
                    <span style="color:#5A6560; font-size:12px;">PREDICTED YIELD</span>
                    <h2 style="margin:4px 0;">{top_yield:,.1f}</h2>
                </div>
            </div>
            <p style="margin:8px 0 0 0; font-size:13px; color:#2E3833;">
                ➔ Selected crop (<b>{selected_item}</b>) predicted yield: <b>{chosen_yield:,.1f}</b> under current inputs.
            </p>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("##### 🔍 Key Drivers (Permutation Importance)")
        st.markdown(
            "- **Crop type (`Item`)** and **location (`Area`)** have the strongest impact on expected yield in validation.\n"
            f"- Current inputs: **Temp = {avg_temp}°C**, **Rainfall = {rainfall} mm/yr**, **Pesticides = {pesticides:,.0f} t**. (The model uses reference year {REFERENCE_YEAR} internally.)"
        )

        st.markdown(f"##### 📊 Ranking of all 10 crops ({TARGET_UNIT})")
        max_val = max(df_res["Predicted Yield"].max(), 1.0)
        for idx, r in df_res.iterrows():
            c1_n, c2_b, c3_v = st.columns([1.3, 2.4, 1.3])
            c1_n.write(f"**#{idx+1} {r['Item']}**")
            pct = max(0, min(100, int((r["Predicted Yield"] / max_val) * 100)))
            c2_b.progress(pct)
            c3_v.write(f"`{r['Predicted Yield']:,.1f}`")

        st.markdown("""
        <div class="limitation-box">
            <b>ℹ️ Limitations:</b> Predictions reflect historical patterns and may not capture sudden weather extremes, soil micro-conditions, pests, or local farming practices.
        </div>
        """, unsafe_allow_html=True)