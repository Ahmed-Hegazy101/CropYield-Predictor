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


class PredictionResponse(BaseModel):
    region: str
    recommended_crop: str
    predicted_yield: float
    unit: str
    rankings: list[CropPrediction]
