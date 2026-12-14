"""Compare crop predictions with each crop's own historical mean in the selected region."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd


CROP_ALIASES = {
    "corn": "Maize", "paddy": "Rice", "paddy dhan": "Rice",
    "ground nut": "Groundnut", "peanut": "Groundnut", "sugar cane": "Sugarcane",
    "ragi": "Finger Millet", "bajra": "Pearl Millet", "chana": "Chickpea",
    "gram": "Chickpea", "bengal gram": "Chickpea", "soyabean": "Soybean",
    "soya bean": "Soybean", "jowar kharif": "Sorghum (Kharif)",
    "kharif sorghum": "Sorghum (Kharif)", "jowar rabi": "Sorghum (Rabi)",
    "rabi sorghum": "Sorghum (Rabi)", "arhar": "Pigeonpea", "tur": "Pigeonpea",
    "pigeon pea": "Pigeonpea",
}

def _key(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return re.sub(r"[^a-z0-9]+", "", str(value).strip().casefold())

def _as_float(value: Any) -> float | None:
    try:
        if value is None or pd.isna(value):
            return None
        number = float(value)
        return number if np.isfinite(number) else None
    except (TypeError, ValueError):
        return None

class DecisionSupportData:
    """In-memory benchmark lookup. No prices, costs, or water data are used."""

    def __init__(
        self,
        *,
        benchmark_records: list[dict[str, Any]] | None,
        history_lookup: dict[tuple[str, str], dict[str, Any]],
        crop_names: list[str],
        latest_historical_year: int | None = None,
    ) -> None:
        self.latest_historical_year = latest_historical_year
        self.history_lookup = history_lookup
        self.crop_lookup = {_key(name): name for name in crop_names}
        self.benchmark_lookup: dict[tuple[str, str], dict[str, Any]] = {}
        for record in benchmark_records or []:
            region = record.get("Region")
            crop_key = _key(record.get("Crop"))
            crop = self.crop_lookup.get(crop_key) or self._alias_crop(crop_key)
            if region and crop:
                self.benchmark_lookup[(_key(region), _key(crop))] = record

    def _alias_crop(self, crop_key: str) -> str | None:
        for alias, canonical in CROP_ALIASES.items():
            if _key(alias) == crop_key:
                return self.crop_lookup.get(_key(canonical), canonical)
        return None

    def _get_benchmark(self, region: str, crop: str) -> dict[str, Any] | None:
        row = self.benchmark_lookup.get((_key(region), _key(crop)))
        if row:
            mean = _as_float(row.get("Historical Mean Yield (kg/ha)"))
            if mean is not None:
                return row
        # Compatibility with the existing repository artifact, which stores
        # expanding Region-Crop history features but no separate benchmark table.
        legacy = self.history_lookup.get((region, crop))
        mean = _as_float(legacy.get("RC_HistMean")) if legacy else None
        if mean is None:
            return None
        return {
            "Historical Mean Yield (kg/ha)": mean,
            "Historical Median Yield (kg/ha)": None,
            "Historical Std (kg/ha)": _as_float(legacy.get("RC_HistStd")),
            "Historical Q25 (kg/ha)": None,
            "Historical Q75 (kg/ha)": None,
            "Historical Years": int(_as_float(legacy.get("RC_HistCount")) or 0),
            "Benchmark Source": "Same Region-Crop full history (legacy artifact)",
            "Benchmark Start Year": None,
            "Benchmark End Year": self.latest_historical_year,
        }

    def enrich_and_rank(self, region: str, predictions: list[dict[str, Any]]) -> dict[str, Any]:
        rows: list[dict[str, Any]] = []
        for prediction in predictions:
            row = dict(prediction)
            benchmark = self._get_benchmark(region, row["crop"])
            mean = _as_float(benchmark.get("Historical Mean Yield (kg/ha)")) if benchmark else None
            median = _as_float(benchmark.get("Historical Median Yield (kg/ha)")) if benchmark else None
            std = _as_float(benchmark.get("Historical Std (kg/ha)")) if benchmark else None
            q25 = _as_float(benchmark.get("Historical Q25 (kg/ha)")) if benchmark else None
            q75 = _as_float(benchmark.get("Historical Q75 (kg/ha)")) if benchmark else None
            years = int(_as_float(benchmark.get("Historical Years")) or 0) if benchmark else 0
            predicted = float(row["predicted_yield"])
            difference = predicted - mean if mean is not None else None
            improvement_pct = (
                difference / mean * 100
                if difference is not None and mean is not None and mean > 0
                else None
            )
            z_score = (
                difference / std
                if difference is not None and std is not None and std > 0
                else None
            )

            if mean is None:
                status = "No local historical benchmark"
            elif difference is not None and difference > 0:
                status = "Above its historical mean"
            elif difference is not None and difference < 0:
                status = "Below its historical mean"
            else:
                status = "At its historical mean"

            row.update({
                "historical_mean_yield": mean,
                "historical_median_yield": median,
                "historical_std_yield": std,
                "historical_q25_yield": q25,
                "historical_q75_yield": q75,
                "historical_years": years,
                "benchmark_source": benchmark.get("Benchmark Source") if benchmark else None,
                "benchmark_start_year": _as_float(benchmark.get("Benchmark Start Year")) if benchmark else None,
                "benchmark_end_year": _as_float(benchmark.get("Benchmark End Year")) if benchmark else None,
                "difference_from_historical_mean": difference,
                "difference_vs_historical_mean_pct": improvement_pct,
                "historical_z_score": z_score,
                "above_historical_mean": bool(difference is not None and difference > 0),
                "yield_benchmark_status": status,
            })
            rows.append(row)

        has_any_benchmark = any(row["historical_mean_yield"] is not None for row in rows)
        if has_any_benchmark:
            rows.sort(
                key=lambda row: (
                    row["difference_vs_historical_mean_pct"] is not None,
                    row["difference_vs_historical_mean_pct"] if row["difference_vs_historical_mean_pct"] is not None else float("-inf"),
                    row["difference_from_historical_mean"] if row["difference_from_historical_mean"] is not None else float("-inf"),
                ),
                reverse=True,
            )
            ranking_basis = "relative_improvement_vs_same_region_crop_historical_mean_pct"
            ranking_note = "Ranked by percentage difference from each crop's own historical mean in this region. Crops without a local benchmark are listed last."
        else:
            rows.sort(key=lambda row: row["predicted_yield"], reverse=True)
            ranking_basis = "predicted_yield_fallback_no_local_benchmark"
            ranking_note = "No same-region crop benchmarks were available; results are shown by predicted yield instead."

        best = rows[0] if rows else None
        return {
            "region": region,
            "recommended_crop": best["crop"] if best else None,
            "predicted_yield": best["predicted_yield"] if best else None,
            "unit": best["unit"] if best else "kg/ha",
            "rankings": rows,
            "total_crops": len(rows),
            "ranking_basis": ranking_basis,
            "ranking_note": ranking_note,
            "benchmark_reference_year": self.latest_historical_year,
        }
