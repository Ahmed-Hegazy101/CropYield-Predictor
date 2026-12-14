import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from backend.app.core import config
from backend.app.services.decision_support import DecisionSupportData


LOGGER = logging.getLogger(__name__)


class ModelLoadError(RuntimeError):
    """Raised when the saved model or one of its required files is unusable."""


class PredictionInputError(ValueError):
    """Raised when a request cannot be represented by the saved model."""


@dataclass
class ModelRuntime:
    artifact: dict[str, Any]
    region_defaults: dict[str, dict[str, Any]]
    history_lookup: dict[tuple[str, str], dict[str, Any]]
    numeric_ranges: dict[str, tuple[float, float]]
    model_metrics: dict[str, Any]
    decision_support: DecisionSupportData

    @classmethod
    def load(cls) -> "ModelRuntime":
        required_paths = (
            config.MODEL_PATH,
            config.REGION_DEFAULTS_PATH,
            config.HISTORY_LOOKUP_PATH,
            config.MODEL_METRICS_PATH,
            config.DATASET_PATH,
        )
        missing = [str(path) for path in required_paths if not path.is_file()]
        if missing:
            raise ModelLoadError(f"Required model files are missing: {', '.join(missing)}")

        try:
            artifact = joblib.load(config.MODEL_PATH)
            if not isinstance(artifact, dict) or "model" not in artifact:
                raise ValueError("The artifact does not contain a model entry.")

            feature_order = artifact.get("features")
            if not feature_order or list(artifact["model"].feature_name_) != [
                str(name).replace(" ", "_") for name in feature_order
            ]:
                raise ValueError("The saved model feature order does not match artifact metadata.")

            defaults_frame = pd.read_csv(config.REGION_DEFAULTS_PATH)
            defaults = {
                row["Region"]: {
                    key: (None if pd.isna(value) else value.item() if hasattr(value, "item") else value)
                    for key, value in row.items()
                    if key != "Region"
                }
                for row in defaults_frame.to_dict(orient="records")
            }
            history_frame = pd.read_csv(config.HISTORY_LOOKUP_PATH)
            history = {
                (row["Region"], row["Crop"]): row
                for row in history_frame.to_dict(orient="records")
            }
            metrics = json.loads(config.MODEL_METRICS_PATH.read_text(encoding="utf-8"))
            dataset = pd.read_csv(config.DATASET_PATH)

            numeric_features = artifact["base_numeric_features"]
            ranges = {
                name: (float(dataset[name].min()), float(dataset[name].max()))
                for name in numeric_features
            }
            if set(artifact["categories"]["Region"]) != set(defaults):
                raise ValueError("Region defaults do not match the model's saved region categories.")

            benchmark_records = artifact.get("yield_benchmark_lookup")
            if not benchmark_records and config.YIELD_BENCHMARK_LOOKUP_PATH.is_file():
                benchmark_records = pd.read_csv(config.YIELD_BENCHMARK_LOOKUP_PATH).to_dict(orient="records")

            latest_historical_year = artifact.get("latest_historical_year")
            if latest_historical_year is None and "Year" in dataset:
                latest_historical_year = int(dataset["Year"].max())

            decision_support = DecisionSupportData(
                benchmark_records=benchmark_records,
                history_lookup=history,
                crop_names=list(artifact["categories"]["Crop"]),
                latest_historical_year=int(latest_historical_year) if latest_historical_year is not None else None,
            )

            return cls(artifact, defaults, history, ranges, metrics, decision_support)
        except Exception as exc:
            LOGGER.exception("Model initialization failed")
            raise ModelLoadError(f"Could not load a compatible model: {exc}") from exc

    @property
    def target_unit(self) -> str:
        return self.artifact["target_unit"]

    def metadata(self) -> dict[str, Any]:
        categories = self.artifact["categories"]
        base_numeric = self.artifact["base_numeric_features"]
        labels = {
            "Temperature": "Temperature",
            "Rainfall": "Rainfall",
            "Humidity": "Humidity",
            "pH": "Soil pH",
            "Nitrogen": "Nitrogen",
            "Phosphorus": "Phosphorus",
            "Potassium": "Potassium",
            "Fertilizer": "Fertilizer",
            "Pesticide": "Pesticide",
        }
        input_fields = [
            {
                "key": "soil_type",
                "label": "Soil type",
                "type": "select",
                "options": categories["Soil Type"],
            }
        ]
        for feature in base_numeric:
            low, high = self.numeric_ranges[feature]
            input_fields.append(
                {
                    "key": _api_key(feature),
                    "label": labels[feature],
                    "type": "number",
                    "unit": None,
                    "minimum": low,
                    "maximum": high,
                }
            )

        return {
            "target": self.artifact["target"],
            "target_unit": self.target_unit,
            "crop_options": categories["Crop"],
            "region_options": categories["Region"],
            "region_defaults": {
                region: {
                    _api_key(name): value
                    for name, value in defaults.items()
                }
                for region, defaults in self.region_defaults.items()
            },
            "input_fields": input_fields,
            "model_metrics": self.model_metrics,
            "decision_support": {
                "ranking_method": "Predicted yield compared with each crop's own historical mean in the selected region",
                "ranking_basis": "difference_vs_historical_mean_pct descending",
                "benchmark_reference_year": self.decision_support.latest_historical_year,
                "benchmark_geography": "Same Region + Crop; no cross-region mean substitution",
            },
        }

    def resolve_inputs(self, region: str, overrides: dict[str, Any]) -> dict[str, Any]:
        if region not in self.region_defaults:
            raise PredictionInputError("Choose a region supported by the saved model.")

        default = self.region_defaults[region]
        inputs = dict(default)
        for api_name, value in overrides.items():
            if value is not None:
                model_name = _model_feature(api_name)
                if model_name not in inputs:
                    raise PredictionInputError(f"Unsupported input field: {api_name}")
                inputs[model_name] = value

        if inputs.get("Soil Type") not in self.artifact["categories"]["Soil Type"]:
            raise PredictionInputError("Choose a soil type supported by the saved model.")
        for feature, (minimum, maximum) in self.numeric_ranges.items():
            value = inputs[feature]
            if not np.isfinite(value) or not minimum <= value <= maximum:
                raise PredictionInputError(
                    f"{feature} must be between {minimum:g} and {maximum:g}, based on the training data."
                )
        return inputs

    def predict(self, region: str, overrides: dict[str, Any]) -> dict[str, Any]:
        inputs = self.resolve_inputs(region, overrides)

        model = self.artifact["model"]
        categories = self.artifact["categories"]
        history_medians = self.artifact["history_medians"]
        features = self.artifact["features"]
        categorical = self.artifact["categorical_features"]
        history_features = self.artifact["historical_features"]
        predictions = []

        for crop in categories["Crop"]:
            row: dict[str, Any] = {
                "Region": region,
                "Crop": crop,
                "Season": self.artifact["season_by_crop"].get(crop, "Kharif"),
                "Soil Type": inputs["Soil Type"],
                **{name: inputs[name] for name in self.artifact["base_numeric_features"]},
            }
            history = self.history_lookup.get((region, crop), {})
            for feature in history_features:
                value = history.get(feature)
                row[feature] = (
                    float(history_medians[feature])
                    if value is None or pd.isna(value)
                    else float(value)
                )

            frame = pd.DataFrame([row], columns=features)
            for name in categorical:
                frame[name] = pd.Categorical(
                    frame[name].astype(str), categories=categories[name]
                )
            for name in self.artifact["base_numeric_features"] + history_features:
                frame[name] = pd.to_numeric(frame[name], errors="coerce")

            value = max(0.0, float(model.predict(frame)[0]))
            predictions.append({"crop": crop, "predicted_yield": value, "unit": self.target_unit})

        enriched = self.decision_support.enrich_and_rank(region, predictions)
        enriched["unit"] = self.target_unit
        return enriched

def _api_key(model_name: str) -> str:
    mapping = {"pH": "ph", "Soil Type": "soil_type"}
    return mapping.get(model_name, model_name.lower())


def _model_feature(api_name: str) -> str:
    mapping = {
        "soil_type": "Soil Type",
        "ph": "pH",
        "temperature": "Temperature",
        "rainfall": "Rainfall",
        "humidity": "Humidity",
        "nitrogen": "Nitrogen",
        "phosphorus": "Phosphorus",
        "potassium": "Potassium",
        "fertilizer": "Fertilizer",
        "pesticide": "Pesticide",
    }
    try:
        return mapping[api_name]
    except KeyError as exc:
        raise PredictionInputError(f"Unsupported input field: {api_name}") from exc
