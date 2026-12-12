# --- Cell 3 ---
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from IPython.display import display

from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.ensemble import RandomForestRegressor, ExtraTreesRegressor
from sklearn.model_selection import ParameterSampler
from sklearn.base import clone

RANDOM_STATE = 42
TARGET = "hg/ha_yield"
GRAIN_KEYS = ["Area", "Item", "Year"]
CATEGORICAL_FEATURES = ["Area", "Item"]
NUMERICAL_FEATURES = [
    "average_rain_fall_mm_per_year",
    "pesticides_tonnes",
    "avg_temp",
]
FEATURES = CATEGORICAL_FEATURES + NUMERICAL_FEATURES

# Set an explicit path here if automatic detection does not find your file. your project already has a data-integration process, and the Streamlit application should potentially use that structure instead of asking users to manual your project already has a data-integration process, and the Streamlit application should potentially use that structure instead of asking users to manually enter every available variable.ly enter every available variable.
DATA_PATH = Path("data/yield_df.csv")

candidate_paths = [
    Path("data/yield_df.csv"),
    Path("yield_df.csv"),
    Path("output/dataset_sample.csv"),
    Path("dataset_sample.csv"),
]
if DATA_PATH is not None:
    data_path = Path(DATA_PATH)
else:
    data_path = next((p for p in candidate_paths if p.exists()), None)

if data_path is None or not data_path.exists():
    raise FileNotFoundError(
        "Could not find the dataset. Place yield_df.csv in data/, or edit DATA_PATH. "
        f"Searched: {[str(p) for p in candidate_paths]}"
    )

print(f"Dataset path: {data_path.resolve()}")

# --- Cell 5 ---
raw_df = pd.read_csv(data_path)

# Remove an exported DataFrame index if present; it is not a predictive feature.
unnamed_cols = [c for c in raw_df.columns if str(c).startswith("Unnamed:")]
raw_df = raw_df.drop(columns=unnamed_cols, errors="ignore")
raw_df.columns = [str(c).strip() for c in raw_df.columns]

required_columns = GRAIN_KEYS + [TARGET] + NUMERICAL_FEATURES
missing_columns = [c for c in required_columns if c not in raw_df.columns]
if missing_columns:
    raise ValueError(f"Required columns are missing: {missing_columns}\nFound: {list(raw_df.columns)}")

# Convert expected numeric columns to numeric values; invalid strings become NaN
# and will be reported / handled later in the preprocessing pipeline.
for col in ["Year", TARGET] + NUMERICAL_FEATURES:
    raw_df[col] = pd.to_numeric(raw_df[col], errors="coerce")

if raw_df[["Area", "Item", "Year", TARGET]].isna().any().any():
    raise ValueError("Area, Item, Year, and the target must be present for every source row. "
                     "Inspect the missing-value report before continuing.")

print(f"Raw shape: {raw_df.shape[0]:,} rows × {raw_df.shape[1]} columns")
print(f"Exact duplicate rows: {raw_df.duplicated().sum():,}")
print(f"Countries: {raw_df['Area'].nunique(dropna=True):,}")
print(f"Crop types: {raw_df['Item'].nunique(dropna=True):,}")
print(f"Year range: {raw_df['Year'].min():.0f}–{raw_df['Year'].max():.0f}")

display(raw_df.head())
display(raw_df.dtypes.rename("dtype").to_frame())

# --- Cell 7 ---
missing_report = pd.DataFrame({
    "missing_count": raw_df.isna().sum(),
    "missing_percent": raw_df.isna().mean().mul(100).round(2),
})
display(missing_report)

key_sizes = raw_df.groupby(GRAIN_KEYS, dropna=False).size()
repeated_key_groups = int((key_sizes > 1).sum())
unique_observations = int(key_sizes.size)

invariant_columns = [TARGET, "average_rain_fall_mm_per_year", "pesticides_tonnes"]
consistency_rows = []
for col in invariant_columns:
    nunique_per_key = raw_df.groupby(GRAIN_KEYS, dropna=False)[col].nunique(dropna=False)
    conflicting_groups = int((nunique_per_key > 1).sum())
    consistency_rows.append({
        "column": col,
        "groups_with_conflicting_values": conflicting_groups,
        "max_distinct_values_in_a_group": int(nunique_per_key.max()),
    })
consistency_report = pd.DataFrame(consistency_rows)
display(consistency_report)

if (consistency_report["groups_with_conflicting_values"] > 0).any():
    raise ValueError(
        "At least one target / non-temperature feature changes within an Area-Item-Year group. "
        "Investigate the source records before aggregating."
    )

print(f"Repeated Area-Item-Year groups: {repeated_key_groups:,}")
print(f"Unique Area-Item-Year groups: {unique_observations:,}")
print(f"Rows in excess of one row per group: {len(raw_df) - unique_observations:,}")

# --- Cell 9 ---
# One crop-level row per country-crop-year for fields verified as constant.
crop_year_df = (
    raw_df.groupby(GRAIN_KEYS, as_index=False, dropna=False)
    .agg(
        **{
            TARGET: (TARGET, "first"),
            "average_rain_fall_mm_per_year": ("average_rain_fall_mm_per_year", "first"),
            "pesticides_tonnes": ("pesticides_tonnes", "first"),
        },
        source_rows=(TARGET, "size"),
    )
)

# One mean temperature value for each country-year.
temp_by_country_year = (
    raw_df.groupby(["Area", "Year"], as_index=False, dropna=False)
    .agg(avg_temp=("avg_temp", "mean"))
)

# Every crop-year observation must match one country-year temperature record.
df = crop_year_df.merge(
    temp_by_country_year,
    on=["Area", "Year"],
    how="left",
    validate="many_to_one",
    indicator=True,
)

unmatched_temp = int((df["_merge"] != "both").sum())
df = df.drop(columns="_merge")
if unmatched_temp:
    raise ValueError(f"{unmatched_temp} crop-year rows did not match a country-year temperature value.")

if df.duplicated(GRAIN_KEYS).any():
    raise AssertionError("Data-grain correction failed: duplicate Area-Item-Year keys remain.")

print(f"Rows after data-grain correction: {len(df):,}")
print(f"Unique Area-Item-Year keys: {df[GRAIN_KEYS].drop_duplicates().shape[0]:,}")
print(f"Unmatched country-year temperature keys: {unmatched_temp}")
print(f"Years represented: {sorted(df['Year'].dropna().astype(int).unique().tolist())}")

# --- Cell 11 ---
print("Cleaned dataset overview")
overview = pd.DataFrame({
    "value": {
        "observations": len(df),
        "countries": df["Area"].nunique(),
        "crop_types": df["Item"].nunique(),
        "first_year": int(df["Year"].min()),
        "last_year": int(df["Year"].max()),
        "missing_cells": int(df[FEATURES + [TARGET]].isna().sum().sum()),
        "duplicate_observation_keys": int(df.duplicated(GRAIN_KEYS).sum()),
        "target_mean_hg_per_ha": df[TARGET].mean(),
        "target_median_hg_per_ha": df[TARGET].median(),
        "target_skewness": df[TARGET].skew(),
    }
})
display(overview)

years_present = sorted(df["Year"].dropna().astype(int).unique())
missing_calendar_years = sorted(set(range(int(df["Year"].min()), int(df["Year"].max()) + 1)) - set(years_present))
print(f"Calendar years with no observations inside the range: {missing_calendar_years}")

fig, axes = plt.subplots(1, 2, figsize=(14, 4))
axes[0].hist(df[TARGET], bins=50)
axes[0].set_title("Crop yield distribution")
axes[0].set_xlabel("Yield (hg/ha)")
axes[0].set_ylabel("Number of observations")
axes[1].boxplot(df[TARGET].dropna(), vert=False)
axes[1].set_title("Crop yield: overall boxplot")
axes[1].set_xlabel("Yield (hg/ha)")
plt.tight_layout()
plt.show()

fig, ax = plt.subplots(figsize=(11, 4))
(df.groupby("Item")[TARGET].median().sort_values(ascending=False)
   .plot(kind="bar", ax=ax))
ax.set_title("Median yield by crop")
ax.set_ylabel("Median yield (hg/ha)")
ax.set_xlabel("Crop")
plt.xticks(rotation=40, ha="right")
plt.tight_layout()
plt.show()

# --- Cell 14 ---
train_df = df[df["Year"].between(1990, 2008)].copy()
val_df = df[df["Year"].between(2009, 2010)].copy()
test_df = df[df["Year"].between(2011, 2013)].copy()


# Validate that observation keys do not overlap between splits.
train_keys = set(map(tuple, train_df[GRAIN_KEYS].to_numpy()))
val_keys = set(map(tuple, val_df[GRAIN_KEYS].to_numpy()))
test_keys = set(map(tuple, test_df[GRAIN_KEYS].to_numpy()))
assert train_keys.isdisjoint(val_keys)
assert train_keys.isdisjoint(test_keys)
assert val_keys.isdisjoint(test_keys)

split_summary = pd.DataFrame([
    {"split": "Train", "rows": len(train_df), "min_year": train_df.Year.min(), "max_year": train_df.Year.max()},
    {"split": "Validation", "rows": len(val_df), "min_year": val_df.Year.min(), "max_year": val_df.Year.max()},
    {"split": "Test", "rows": len(test_df), "min_year": test_df.Year.min(), "max_year": test_df.Year.max()},
])
display(split_summary)
print("All chronological split and key-disjointness assertions passed.")

# --- Cell 16 ---
X_train = train_df[FEATURES].copy()
y_train = train_df[TARGET].copy()
X_val = val_df[FEATURES].copy()
y_val = val_df[TARGET].copy()
X_test = test_df[FEATURES].copy()
y_test = test_df[TARGET].copy()

def make_preprocessor():
    numeric_pipeline = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])

    categorical_pipeline = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore")),
    ])

    return ColumnTransformer(transformers=[
        ("numeric", numeric_pipeline, NUMERICAL_FEATURES),
        ("categorical", categorical_pipeline, CATEGORICAL_FEATURES),
    ])


def make_pipeline(regressor):
    """Create a fresh preprocessing + estimator pipeline for each model."""
    return Pipeline(steps=[
        ("preprocessor", make_preprocessor()),
        ("regressor", regressor),
    ])

print(f"Predictor columns: {FEATURES}")
print(f"Year included as predictor: {'Year' in FEATURES}")
print("Each model has its own preprocessing pipeline; it is fitted on X_train only.")

# --- Cell 18 ---
models = {
    "Dummy baseline (mean)": make_pipeline(DummyRegressor(strategy="mean")),
    "Ridge regression": make_pipeline(Ridge(alpha=1.0)),
    "Random Forest": make_pipeline(RandomForestRegressor(
        n_estimators=100,
        max_depth=None,
        min_samples_leaf=1,
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )),
}

validation_rows = []
for model_name, model in models.items():
    model.fit(X_train, y_train)
    val_pred = model.predict(X_val)
    validation_rows.append({
        "model": model_name,
        "validation_MAE_hg_ha": mean_absolute_error(y_val, val_pred),
        "validation_RMSE_hg_ha": np.sqrt(mean_squared_error(y_val, val_pred)),
        "validation_R2": r2_score(y_val, val_pred),
    })

validation_results = pd.DataFrame(validation_rows).sort_values(
    "validation_R2", ascending=False
).reset_index(drop=True)
display(validation_results)

# Select only from validation performance.
best_model_name = validation_results.loc[0, "model"]
selected_model_train = models[best_model_name]
print(f"Selected model based on validation R²: {best_model_name}")

# --- Cell 20 ---
from sklearn.ensemble import ExtraTreesRegressor

# Sample a reproducible subset of Random Forest configurations.
rf_parameter_space = {
    "max_depth": [10, 15, 20, 30, None],
    "min_samples_split": [2, 5, 10, 20],
    "min_samples_leaf": [1, 2, 4, 8],
    "max_features": [0.6, 0.8, 1.0],
}

rf_configs = list(ParameterSampler(
    rf_parameter_space,
    n_iter=20,
    random_state=RANDOM_STATE
))

candidate_specs = []
for params in rf_configs:
    candidate_specs.append((
        f"Random Forest {params}",
        RandomForestRegressor(
            n_estimators=250,
            random_state=RANDOM_STATE,
            n_jobs=-1,
            **params
        )
    ))

# Extra Trees is a useful nonlinear comparison; its stronger randomization
# can sometimes reduce variance relative to a standard Random Forest.
for depth in [15, 25, None]:
    for leaf in [2, 4, 8]:
        candidate_specs.append((
            f"Extra Trees depth={depth}, leaf={leaf}",
            ExtraTreesRegressor(
                n_estimators=250,
                max_depth=depth,
                min_samples_split=5,
                min_samples_leaf=leaf,
                max_features=0.8,
                random_state=RANDOM_STATE,
                n_jobs=-1
            )
        ))

tuning_rows = []
fitted_candidates = {}

for candidate_name, estimator in candidate_specs:
    candidate = make_pipeline(estimator)
    candidate.fit(X_train, y_train)

    train_pred = candidate.predict(X_train)
    val_pred = candidate.predict(X_val)

    train_r2 = r2_score(y_train, train_pred)
    val_r2 = r2_score(y_val, val_pred)

    tuning_rows.append({
        "model": candidate_name,
        "train_R2": train_r2,
        "validation_R2": val_r2,
        "R2_gap_train_minus_val": train_r2 - val_r2,
        "train_MAE": mean_absolute_error(y_train, train_pred),
        "validation_MAE": mean_absolute_error(y_val, val_pred),
        "validation_RMSE": np.sqrt(mean_squared_error(y_val, val_pred)),
    })
    fitted_candidates[candidate_name] = candidate

tuning_results = (
    pd.DataFrame(tuning_rows)
    .sort_values("validation_R2", ascending=False)
    .reset_index(drop=True)
)
display(tuning_results.head(15))

# Select using validation R² only. Do not inspect Test while tuning.
best_model_name = tuning_results.loc[0, "model"]
selected_model_train = fitted_candidates[best_model_name]

print(f"Selected candidate: {best_model_name}")
print(f"Training R²: {tuning_results.loc[0, 'train_R2']:.4f}")
print(f"Validation R²: {tuning_results.loc[0, 'validation_R2']:.4f}")
print(f"Train-validation R² gap: {tuning_results.loc[0, 'R2_gap_train_minus_val']:.4f}")

# Visualize the generalization gap for the best candidates.
top_for_plot = tuning_results.head(10).sort_values("validation_R2")
ax = top_for_plot.plot(
    x="model",
    y=["train_R2", "validation_R2"],
    kind="barh",
    figsize=(11, 6)
)
ax.set_title("Train vs Validation R² — top tuned candidates")
ax.set_xlabel("R²")
ax.set_ylabel("Candidate")
plt.tight_layout()
plt.show()

# --- Cell 22 ---
# Refit the exact selected/tuned estimator using Train + Validation.
# clone() keeps its hyperparameters but removes the fitted state.
train_val_df = pd.concat([train_df, val_df], ignore_index=True)
X_train_val = train_val_df[FEATURES].copy()
y_train_val = train_val_df[TARGET].copy()

final_model = clone(selected_model_train)
final_model.fit(X_train_val, y_train_val)

# Fixed reference baseline fitted on the same Train + Validation target.
test_baseline = make_pipeline(DummyRegressor(strategy="mean"))
test_baseline.fit(X_train_val, y_train_val)

final_pred = final_model.predict(X_test)
baseline_pred = test_baseline.predict(X_test)

def regression_metrics(y_true, y_pred):
    return {
        "MAE_hg_ha": mean_absolute_error(y_true, y_pred),
        "RMSE_hg_ha": np.sqrt(mean_squared_error(y_true, y_pred)),
        "R2": r2_score(y_true, y_pred),
    }

test_results = pd.DataFrame([
    {"model": "Dummy baseline (mean)", **regression_metrics(y_test, baseline_pred)},
    {"model": best_model_name, **regression_metrics(y_test, final_pred)},
])
display(test_results)

selected_metrics = regression_metrics(y_test, final_pred)
mae_tonnes_per_ha = selected_metrics["MAE_hg_ha"] / 10_000
mae_share_of_mean = selected_metrics["MAE_hg_ha"] / y_test.mean() * 100
print(f"Selected model: {best_model_name}")
print(f"Test MAE: {selected_metrics['MAE_hg_ha']:,.0f} hg/ha "
      f"({mae_tonnes_per_ha:.2f} tonnes/ha)")
print(f"Test RMSE: {selected_metrics['RMSE_hg_ha']:,.0f} hg/ha")
print(f"Test R²: {selected_metrics['R2']:.3f}")
print(f"MAE as a share of mean test yield: {mae_share_of_mean:.1f}%")

# --- Cell 24 ---
import json
import joblib
from pathlib import Path

ARTIFACT_DIR = Path("artifacts")
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
MODEL_PATH = ARTIFACT_DIR / "crop_yield_model.joblib"
METADATA_PATH = ARTIFACT_DIR / "model_metadata.json"

deployment_metadata = {
    "model_name": best_model_name,
    "target": TARGET,
    "target_unit": "hg/ha",
    "features": FEATURES,
    "categorical_features": CATEGORICAL_FEATURES,
    "numerical_features": NUMERICAL_FEATURES,
    "training_years": [int(train_df["Year"].min()), int(val_df["Year"].max())],
    "test_years": [int(test_df["Year"].min()), int(test_df["Year"].max())],
    "validation_r2": float(tuning_results.iloc[0]["validation_R2"]),
    "validation_mae_hg_ha": float(tuning_results.iloc[0]["validation_MAE"]),
    "test_r2": float(selected_metrics["R2"]),
    "test_mae_hg_ha": float(selected_metrics["MAE_hg_ha"]),
    "test_rmse_hg_ha": float(selected_metrics["RMSE_hg_ha"]),
    "random_state": int(RANDOM_STATE),
}

# Save the entire fitted sklearn Pipeline, not just the regressor.
joblib.dump(final_model, MODEL_PATH)
METADATA_PATH.write_text(
    json.dumps(deployment_metadata, indent=2),
    encoding="utf-8"
)

print(f"Saved model: {MODEL_PATH.resolve()}")
print(f"Saved metadata: {METADATA_PATH.resolve()}")
print("Deployment artifact contains preprocessing and the trained estimator.")

# --- Cell 26 ---

# Residual convention: positive residual = actual > predicted = underprediction.
residuals = y_test.to_numpy() - final_pred
underprediction_pct = (final_pred < y_test.to_numpy()).mean() * 100
overprediction_pct = (final_pred > y_test.to_numpy()).mean() * 100
mean_bias = residuals.mean()

print(f"Underprediction rate: {underprediction_pct:.1f}%")
print(f"Overprediction rate: {overprediction_pct:.1f}%")
print(f"Mean residual (Actual - Predicted): {mean_bias:,.0f} hg/ha")
print("Positive mean residual indicates average underprediction." if mean_bias > 0 else
      "Negative mean residual indicates average overprediction." if mean_bias < 0 else
      "Mean residual is approximately zero.")

fig, axes = plt.subplots(1, 2, figsize=(14, 5))
axes[0].scatter(y_test, final_pred, alpha=0.45)
low = min(float(y_test.min()), float(final_pred.min()))
high = max(float(y_test.max()), float(final_pred.max()))
axes[0].plot([low, high], [low, high], linestyle="--")
axes[0].set_title("Actual vs Predicted Yield")
axes[0].set_xlabel("Actual yield (hg/ha)")
axes[0].set_ylabel("Predicted yield (hg/ha)")

axes[1].scatter(final_pred, residuals, alpha=0.45)
axes[1].axhline(0, linestyle="--")
axes[1].set_title("Residuals vs Predicted")
axes[1].set_xlabel("Predicted yield (hg/ha)")
axes[1].set_ylabel("Residual (actual - predicted)")
plt.tight_layout()
plt.show()

fig, ax = plt.subplots(figsize=(8, 4))
ax.hist(residuals, bins=40)
ax.axvline(0, linestyle="--")
ax.set_title("Test residual distribution")
ax.set_xlabel("Residual (hg/ha)")
ax.set_ylabel("Count")
plt.tight_layout()
plt.show()

# --- Cell 28 ---
error_analysis = test_df[["Area", "Item", "Year", TARGET]].copy()
error_analysis["prediction"] = final_pred
error_analysis["absolute_error"] = np.abs(error_analysis[TARGET] - error_analysis["prediction"])
error_analysis["residual"] = error_analysis[TARGET] - error_analysis["prediction"]

mae_by_crop = (error_analysis.groupby("Item")
               .agg(observations=(TARGET, "size"),
                    MAE_hg_ha=("absolute_error", "mean"),
                    mean_bias_hg_ha=("residual", "mean"))
               .sort_values("MAE_hg_ha", ascending=False))
display(mae_by_crop)

mae_by_year = (error_analysis.groupby("Year")
               .agg(observations=(TARGET, "size"),
                    MAE_hg_ha=("absolute_error", "mean"),
                    mean_bias_hg_ha=("residual", "mean")))
display(mae_by_year)

ax = mae_by_crop["MAE_hg_ha"].sort_values().plot(kind="barh", figsize=(9, 5))
ax.set_title("Test MAE by crop")
ax.set_xlabel("MAE (hg/ha)")
ax.set_ylabel("Crop")
plt.tight_layout()
plt.show()

# --- Cell 30 ---
# Use the selected model fitted on Train (before the final Train+Validation refit)
# so that validation observations are not used to fit the model being interpreted.
perm = permutation_importance(
    selected_model_train,
    X_val,
    y_val,
    scoring="r2",
    n_repeats=5,
    random_state=RANDOM_STATE,
    n_jobs=-1,
)

permutation_df = pd.DataFrame({
    "feature": FEATURES,
    "importance_mean": perm.importances_mean,
    "importance_std": perm.importances_std,
}).sort_values("importance_mean", ascending=False)
display(permutation_df)

ax = permutation_df.sort_values("importance_mean").plot(
    x="feature", y="importance_mean", kind="barh", legend=False,
    xerr=permutation_df.sort_values("importance_mean")["importance_std"],
    figsize=(9, 4),
)
ax.set_title("Permutation importance on validation data")
ax.set_xlabel("Decrease in validation R² after permutation")
ax.set_ylabel("Original input feature")
plt.tight_layout()
plt.show()
