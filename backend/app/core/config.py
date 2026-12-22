"""Application settings loaded from environment variables."""

from __future__ import annotations

from dataclasses import dataclass
import os


def _parse_origins(value: str) -> tuple[str, ...]:
    origins = tuple(origin.strip().rstrip("/") for origin in value.split(",") if origin.strip())
    if not origins or "*" in origins:
        raise ValueError("AEGIS_ALLOWED_ORIGINS must contain one or more explicit origins, never '*'.")
    return origins


@dataclass(frozen=True)
class Settings:
    allowed_origins: tuple[str, ...]
    max_image_bytes: int
    max_audio_bytes: int
    max_video_bytes: int
    max_request_bytes: int
    upload_chunk_bytes: int

    @classmethod
    def from_environment(cls) -> "Settings":
        max_image = int(os.getenv("AEGIS_MAX_IMAGE_BYTES", str(10 * 1024 * 1024)))
        max_audio = int(os.getenv("AEGIS_MAX_AUDIO_BYTES", str(50 * 1024 * 1024)))
        max_video = int(os.getenv("AEGIS_MAX_VIDEO_BYTES", str(200 * 1024 * 1024)))
        return cls(
            # Vite is commonly opened as either localhost or 127.0.0.1 in local development.
            allowed_origins=_parse_origins(
                os.getenv(
                    "AEGIS_ALLOWED_ORIGINS",
                    "http://localhost:5173,http://127.0.0.1:5173",
                )
            ),
            max_image_bytes=max_image,
            max_audio_bytes=max_audio,
            max_video_bytes=max_video,
            # Accounts for multipart metadata while keeping a firm streaming body cap.
            max_request_bytes=int(os.getenv("AEGIS_MAX_REQUEST_BYTES", str(max_video + 1024 * 1024))),
            upload_chunk_bytes=int(os.getenv("AEGIS_UPLOAD_CHUNK_BYTES", str(1024 * 1024))),
        )


settings = Settings.from_environment()
