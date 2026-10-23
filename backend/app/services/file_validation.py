"""Allowlisted, defence-in-depth validation for uploaded media.

Client-side validation is not a security boundary. The backend must
independently validate uploaded files.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from app.core.config import Settings


class UploadValidationError(Exception):
    def __init__(self, code: str, detail: str, status_code: int = 400) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status_code = status_code


@dataclass(frozen=True)
class FormatRule:
    modality: str
    extension: str
    mime_types: frozenset[str]
    max_bytes: int


@dataclass(frozen=True)
class ValidatedMedia:
    modality: str
    extension: str
    size: int
    # Original name is display metadata only: never a filesystem path.
    display_name: str


def _rules(settings: Settings) -> dict[str, FormatRule]:
    return {
        ".jpg": FormatRule("IMAGE", ".jpg", frozenset({"image/jpeg"}), settings.max_image_bytes),
        ".jpeg": FormatRule("IMAGE", ".jpeg", frozenset({"image/jpeg"}), settings.max_image_bytes),
        ".png": FormatRule("IMAGE", ".png", frozenset({"image/png"}), settings.max_image_bytes),
        ".webp": FormatRule("IMAGE", ".webp", frozenset({"image/webp"}), settings.max_image_bytes),
        ".mp4": FormatRule("VIDEO", ".mp4", frozenset({"video/mp4"}), settings.max_video_bytes),
        ".avi": FormatRule("VIDEO", ".avi", frozenset({"video/x-msvideo", "video/avi"}), settings.max_video_bytes),
        ".mov": FormatRule("VIDEO", ".mov", frozenset({"video/quicktime"}), settings.max_video_bytes),
        ".mkv": FormatRule("VIDEO", ".mkv", frozenset({"video/x-matroska", "video/mkv"}), settings.max_video_bytes),
        ".webm": FormatRule("VIDEO", ".webm", frozenset({"video/webm"}), settings.max_video_bytes),
        ".mp3": FormatRule("AUDIO", ".mp3", frozenset({"audio/mpeg", "audio/mp3"}), settings.max_audio_bytes),
        ".wav": FormatRule("AUDIO", ".wav", frozenset({"audio/wav", "audio/x-wav", "audio/wave"}), settings.max_audio_bytes),
        ".m4a": FormatRule("AUDIO", ".m4a", frozenset({"audio/mp4", "audio/x-m4a"}), settings.max_audio_bytes),
        ".aac": FormatRule("AUDIO", ".aac", frozenset({"audio/aac"}), settings.max_audio_bytes),
        ".ogg": FormatRule("AUDIO", ".ogg", frozenset({"audio/ogg", "audio/vorbis"}), settings.max_audio_bytes),
    }


def rule_for(filename: str | None, content_type: str | None, settings: Settings) -> FormatRule:
    # Path.name prevents directory fragments influencing parsing; it is not used for storage.
    extension = Path(filename or "").name.lower()
    extension = Path(extension).suffix
    rule = _rules(settings).get(extension)
    if not rule:
        raise UploadValidationError("UNSUPPORTED_FILE", "Unsupported media format.")
    supplied_mime = (content_type or "").split(";", 1)[0].strip().lower()
    if not supplied_mime or supplied_mime not in rule.mime_types:
        raise UploadValidationError("INVALID_MEDIA_TYPE", "The declared media type does not match the selected format.")
    return rule


def validate_signature(stream: BinaryIO, rule: FormatRule) -> None:
    stream.seek(0)
    header = stream.read(4096)
    stream.seek(0)
    if not _signature_matches(header, rule.extension):
        raise UploadValidationError("INVALID_MEDIA_CONTENT", "The file content does not match the selected media format.")


def _signature_matches(header: bytes, extension: str) -> bool:
    if extension in {".jpg", ".jpeg"}:
        return header.startswith(b"\xff\xd8\xff")
    if extension == ".png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    if extension == ".webp":
        return header.startswith(b"RIFF") and header[8:12] == b"WEBP"
    if extension == ".avi":
        return header.startswith(b"RIFF") and header[8:12] == b"AVI "
    if extension == ".wav":
        return header.startswith(b"RIFF") and header[8:12] == b"WAVE"
    if extension in {".mp4", ".mov", ".m4a"}:
        # ISO Base Media files identify their container via ftyp.
        return len(header) >= 12 and header[4:8] == b"ftyp" and _iso_brand_matches(header, extension)
    if extension in {".mkv", ".webm"}:
        return header.startswith(b"\x1a\x45\xdf\xa3") and (extension != ".webm" or b"webm" in header)
    if extension == ".ogg":
        return header.startswith(b"OggS")
    if extension == ".mp3":
        return header.startswith(b"ID3") or (len(header) >= 2 and header[0] == 0xff and header[1] & 0xe0 == 0xe0)
    if extension == ".aac":
        return len(header) >= 2 and header[0] == 0xff and header[1] & 0xf6 == 0xf0
    return False


def _iso_brand_matches(header: bytes, extension: str) -> bool:
    brand = header[8:12]
    acceptable = {
        ".mp4": {b"isom", b"iso2", b"mp41", b"mp42", b"avc1", b"dash"},
        ".mov": {b"qt  "},
        ".m4a": {b"M4A ", b"M4B ", b"isom", b"mp42"},
    }
    return brand in acceptable[extension]
