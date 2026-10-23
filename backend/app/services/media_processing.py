"""Temporary upload handling and future model-inference boundary."""

from __future__ import annotations

from pathlib import Path
import tempfile

from fastapi import UploadFile

from app.core.config import Settings
from app.services.file_validation import UploadValidationError, ValidatedMedia, validate_signature


async def write_validated_upload(upload: UploadFile, rule, settings: Settings) -> tuple[Path, ValidatedMedia]:
    """Bound file I/O and server-generated temporary names; caller owns cleanup."""
    total = 0
    temp_file = tempfile.NamedTemporaryFile(prefix="aegis-", suffix=".upload", delete=False)
    temp_path = Path(temp_file.name)
    try:
        with temp_file:
            while chunk := await upload.read(settings.upload_chunk_bytes):
                total += len(chunk)
                if total > rule.max_bytes:
                    raise UploadValidationError("FILE_TOO_LARGE", "The uploaded file exceeds the permitted size.", 413)
                temp_file.write(chunk)
        if total == 0:
            raise UploadValidationError("EMPTY_FILE", "The uploaded file is empty.")
        with temp_path.open("rb") as stream:
            validate_signature(stream, rule)
        return temp_path, ValidatedMedia(rule.modality, rule.extension, total, Path(upload.filename or "").name)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()


class ModelService:
    """Explicit future integration point for EfficientNet, Transformer, and ResNet models."""

    async def analyze(self, media_path: Path, media: ValidatedMedia):
        # No placeholder prediction: model deployment is intentionally required.
        return None


model_service = ModelService()
