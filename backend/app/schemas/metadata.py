from typing import Any, Literal

from pydantic import BaseModel, Field


class InputFieldMetadata(BaseModel):
    key: str
    label: str
    type: Literal["number", "select"]
    unit: str | None = None
    minimum: float | None = None
    maximum: float | None = None
    options: list[str] | None = None


class MetadataResponse(BaseModel):
    target: str
    target_unit: str
    crop_options: list[str]
    region_options: list[str]
    region_defaults: dict[str, dict[str, Any]]
    input_fields: list[InputFieldMetadata]
    model_metrics: dict[str, Any]
    decision_support: dict[str, Any] = Field(default_factory=dict)
