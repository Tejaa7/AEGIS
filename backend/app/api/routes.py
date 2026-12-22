"""Public API routes."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.schemas.responses import AnalysisUnavailableResponse, ErrorResponse, HealthResponse
from app.services.file_validation import UploadValidationError, rule_for
from app.services.media_processing import (
    InvalidImageError,
    ModelUnavailableError,
    model_service,
    write_validated_upload,
)

router = APIRouter(prefix="/api")


def error_response(error: UploadValidationError) -> JSONResponse:
    return JSONResponse(status_code=error.status_code, content=ErrorResponse(code=error.code, detail=error.detail).model_dump())


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(analysis_available=model_service.available)


@router.post("/analyze")
async def analyze(request: Request, media: UploadFile = File(...)):
    # Reject extra file parts rather than silently selecting only the expected one.
    form = await request.form()
    file_parts = [value for _, value in form.multi_items() if hasattr(value, "filename") and hasattr(value, "read")]
    if len(form.getlist("media")) != 1 or len(file_parts) != 1:
        return JSONResponse(status_code=400, content=ErrorResponse(code="INVALID_UPLOAD", detail="Submit exactly one media file.").model_dump())
    try:
        rule = rule_for(media.filename, media.content_type, settings)
        temp_path, validated = await write_validated_upload(media, rule, settings)
    except UploadValidationError as error:
        return error_response(error)

    try:
        result = await run_in_threadpool(model_service.analyze, temp_path, validated)
        if result is not None:
            return result
        unavailable = AnalysisUnavailableResponse(modality=validated.modality)
        return JSONResponse(status_code=503, content=unavailable.model_dump())
    except InvalidImageError as error:
        return JSONResponse(
            status_code=400,
            content=ErrorResponse(code="INVALID_IMAGE", detail=str(error)).model_dump(),
        )
    except ModelUnavailableError:
        unavailable = AnalysisUnavailableResponse(modality=validated.modality)
        return JSONResponse(status_code=503, content=unavailable.model_dump())
    finally:
        # No permanent storage in Phase 1. Never log or return the temp path.
        Path(temp_path).unlink(missing_ok=True)
