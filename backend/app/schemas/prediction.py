from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


FiniteFloat = Annotated[float, Field(allow_inf_nan=False)]


class ScenarioOverrides(BaseModel):
    model_config = ConfigDict(extra="forbid")

    temperature: FiniteFloat | None = None
    rainfall: FiniteFloat | None = None
    humidity: FiniteFloat | None = None
    soil_type: str | None = None
    ph: FiniteFloat | None = None
    nitrogen: FiniteFloat | None = None
    phosphorus: FiniteFloat | None = None
    potassium: FiniteFloat | None = None
    fertilizer: FiniteFloat | None = None
    pesticide: FiniteFloat | None = None


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    region: str = Field(min_length=1)
    inputs: ScenarioOverrides = Field(default_factory=ScenarioOverrides)


class CropPrediction(BaseModel):
    crop: str
    predicted_yield: float
    unit: str
    historical_mean_yield: float | None = None
    historical_median_yield: float | None = None
    historical_std_yield: float | None = None
    historical_q25_yield: float | None = None
    historical_q75_yield: float | None = None
    historical_years: int | None = None
    benchmark_source: str | None = None
    benchmark_start_year: float | None = None
    benchmark_end_year: float | None = None
    difference_from_historical_mean: float | None = None
    difference_vs_historical_mean_pct: float | None = None
    historical_z_score: float | None = None
    above_historical_mean: bool | None = None
    yield_benchmark_status: str | None = None


class PredictionResponse(BaseModel):
    region: str
    recommended_crop: str | None
    predicted_yield: float | None
    unit: str
    rankings: list[CropPrediction]
    total_crops: int = 0
    ranking_basis: str
    ranking_note: str
    benchmark_reference_year: int | None = None
