"""Load the local image classifier and run inference on validated uploads."""

from __future__ import annotations

import logging
from pathlib import Path
from threading import Lock

from fastapi import UploadFile

from app.core.config import Settings
from app.services.file_validation import (
    FormatRule,
    UploadValidationError,
    ValidatedMedia,
    validate_signature,
)

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
IMAGE_CHECKPOINT = PROJECT_ROOT / "models" / "image" / "EfficientNet-B0" / "best_model.pth"


class InvalidImageError(Exception):
    """The upload has a supported header but cannot be decoded as an image."""


class ModelUnavailableError(Exception):
    """The trained image model or its runtime dependencies are unavailable."""


class ModelService:
    """Cached EfficientNet-B0 inference service for the trained face model."""

    def __init__(self, checkpoint_path: Path = IMAGE_CHECKPOINT) -> None:
        self.checkpoint_path = checkpoint_path
        self._lock = Lock()
        self._model = None
        self._transform = None
        self._class_names: list[str] = []
        self._device = None

    @property
    def available(self) -> bool:
        return self.checkpoint_path.is_file()

    def _load(self) -> None:
        if self._model is not None:
            return

        with self._lock:
            if self._model is not None:
                return
            if not self.checkpoint_path.is_file():
                raise ModelUnavailableError("The trained image checkpoint is missing.")

            try:
                import torch
                from torchvision import models, transforms
            except Exception as error:
                logger.exception("Image inference dependencies could not be loaded")
                raise ModelUnavailableError("Image inference dependencies are unavailable.") from error

            try:
                checkpoint = torch.load(
                    self.checkpoint_path,
                    map_location="cpu",
                    weights_only=True,
                )
                class_names = checkpoint["class_names"]
                image_size = int(checkpoint["image_size"])
                if class_names != ["FAKE", "REAL"] or image_size <= 0:
                    raise ValueError("Unexpected classifier metadata")

                model = models.efficientnet_b0(weights=None)
                model.classifier[1] = torch.nn.Linear(
                    model.classifier[1].in_features,
                    len(class_names),
                )
                model.load_state_dict(checkpoint["model_state_dict"], strict=True)

                device = torch.device(
                    "mps" if torch.backends.mps.is_available() else "cpu"
                )
                model.to(device)
                model.eval()
                transform = transforms.Compose(
                    [
                        transforms.Resize((image_size, image_size)),
                        transforms.ToTensor(),
                        transforms.Normalize(
                            [0.485, 0.456, 0.406],
                            [0.229, 0.224, 0.225],
                        ),
                    ]
                )
            except Exception as error:
                logger.exception("The image checkpoint could not be loaded")
                raise ModelUnavailableError("The trained image model could not be loaded.") from error

            self._model = model
            self._transform = transform
            self._class_names = class_names
            self._device = device

    def analyze(self, media_path: Path, media: ValidatedMedia) -> dict | None:
        if media.modality != "IMAGE":
            return None

        self._load()

        try:
            from PIL import Image, UnidentifiedImageError

            with Image.open(media_path) as opened_image:
                image = opened_image.convert("RGB")
        except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as error:
            raise InvalidImageError("The uploaded file could not be decoded as an image.") from error

        try:
            import torch

            tensor = self._transform(image).unsqueeze(0).to(self._device)
            with torch.inference_mode():
                probabilities = torch.softmax(self._model(tensor), dim=1)[0]
            prediction_index = int(torch.argmax(probabilities).item())
            return {
                "prediction": self._class_names[prediction_index],
                "confidence": float(probabilities[prediction_index].item()),
                "modality": "IMAGE",
            }
        except Exception as error:
            logger.exception("Image inference failed")
            raise ModelUnavailableError("Image inference failed.") from error


model_service = ModelService()


async def write_validated_upload(upload: UploadFile, rule: FormatRule, settings: Settings):
    """Bound file I/O and server-generated temporary names; caller owns cleanup."""
    import tempfile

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
