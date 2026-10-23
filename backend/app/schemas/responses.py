"""Stable, intentionally minimal public response schemas."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "aegis-backend"
    analysis_available: bool = False


class ErrorResponse(BaseModel):
    code: str
    detail: str


class AnalysisUnavailableResponse(ErrorResponse):
    code: str = "ANALYSIS_UNAVAILABLE"
    detail: str = "The analysis pipeline is not available yet. Please try again later."
    modality: str


class FutureAnalysisResponse(BaseModel):
    """Reserved response shape for a future inference adapter."""

    prediction: str
    confidence: float = Field(ge=0, le=1)
    modality: str
