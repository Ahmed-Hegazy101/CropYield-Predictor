import streamlit as st
import pandas as pd
import joblib
import os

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

MODEL_PATH = "model/yield_model.joblib"

@st.cache_resource
def load_model():
    if os.path.exists(MODEL_PATH):
        return joblib.load(MODEL_PATH), True
    return None, False

model, is_real_model = load_model()

# عدّل القوائم دي لتطابق القيم الموجودة في الداتا سيت عندكم
ITEMS = ["Wheat", "Maize", "Potatoes", "Rice, paddy", "Soybeans", "Cassava"]
AREAS = ["Egypt", "India", "Brazil", "United States", "France"]

def predict_yield(item, area, avg_temp, pesticides_tonnes, rainfall):
    if is_real_model:
        input_df = pd.DataFrame([{
            "Item": item,
            "Area": area,
            "avg_temp": avg_temp,
            "pesticides_tonnes": pesticides_tonnes,
            "average_rain_fall_mm_per_year": rainfall
        }])
        return float(model.predict(input_df)[0])
    else:
        score = 3500 + (rainfall * 0.4) - (pesticides_tonnes * 0.002) - abs(avg_temp - 22) * 40
        return round(max(score, 500), 1)

st.markdown("""
<div class="main-header">
    <div class="sub-tag">— INTELLIGENT AGRICULTURAL PLANNING</div>
    <h1 style="margin:6px 0;">Crop Yield Prediction</h1>
    <p style="color:#5A6560;">Enter region, crop, climate, and pesticide inputs to predict expected yield and compare candidate crops.</p>
</div>
""", unsafe_allow_html=True)

if not is_real_model:
    st.warning("⚠️ Running in preview mode (`model/yield_model.joblib` not found yet). Run the export cell in your notebook to save the model.")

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
    if avg_temp < -5 or avg_temp > 50:
        errors.append("Average temperature is outside a realistic agricultural range (-5°C to 50°C).")
    if rainfall == 0 and selected_item in ["Rice, paddy", "Maize"]:
        errors.append(f"Warning: 0 mm rainfall is critical for {selected_item} without supplemental irrigation.")

    if errors:
        for e in errors:
            st.error(e)
    else:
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
            f"- Current inputs: **Temp = {avg_temp}°C**, **Rainfall = {rainfall} mm/yr**, **Pesticides = {pesticides:,.0f} t**."
        )

        st.markdown("##### 📊 Crops Comparison")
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