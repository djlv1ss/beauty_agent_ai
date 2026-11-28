from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator

LEVELS = {"none", "low", "moderate", "high", "unclear"}


class ExtractionResult(BaseModel):
    """Mijoz xabaridan ajratilgan, VALIDATSIYA qilingan ma'lumotlar."""

    name: str | None = None
    age: int | None = None
    skin_type: str | None = None
    skin_concerns: list[str] = Field(default_factory=list)
    language: str | None = None


class FeatureObservation(BaseModel):
    level: str = "unclear"
    note: str = ""

    @field_validator("level", mode="before")
    @classmethod
    def _norm_level(cls, v: Any) -> str:
        v = str(v).strip().lower() if v is not None else "unclear"
        return v if v in LEVELS else "unclear"

    @field_validator("note", mode="before")
    @classmethod
    def _norm_note(cls, v: Any) -> str:
        return str(v)[:300] if v else ""


class RecommendedService(BaseModel):
    service_id: str
    reason: str = ""


class AnalysisResult(BaseModel):
    face_visible: bool = True
    image_quality: str = "acceptable"
    quality_issue: str = ""
    observations: dict[str, FeatureObservation] = Field(default_factory=dict)
    summary: str = ""
    recommended_services: list[RecommendedService] = Field(default_factory=list)
    home_care_tips: list[str] = Field(default_factory=list)
    see_specialist: bool = False
    client_message: str = ""

    @field_validator("image_quality", mode="before")
    @classmethod
    def _norm_quality(cls, v: Any) -> str:
        v = str(v).strip().lower() if v else "acceptable"
        return v if v in {"good", "acceptable", "poor"} else "acceptable"

    @property
    def is_unusable(self) -> bool:
        return (not self.face_visible) or self.image_quality == "poor"
