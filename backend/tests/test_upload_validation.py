from pathlib import Path

import pytest

from app.api import routes
from app.core.config import Settings


JPEG = b"\xff\xd8\xff\xe0" + b"AEGIS" + b"\xff\xd9"
PNG = b"\x89PNG\r\n\x1a\n" + b"AEGIS"


def upload(client, filename, content, content_type):
    return client.post("/api/analyze", files={"media": (filename, content, content_type)})


def test_valid_image_returns_model_prediction(client, monkeypatch):
    monkeypatch.setattr(
        routes.model_service,
        "analyze",
        lambda _path, _media: {
            "prediction": "FAKE",
            "confidence": 0.9,
            "modality": "IMAGE",
        },
    )
    response = upload(client, "sample.jpg", JPEG, "image/jpeg")

    assert response.status_code == 200
    assert response.json() == {
        "prediction": "FAKE",
        "confidence": 0.9,
        "modality": "IMAGE",
    }


@pytest.mark.parametrize("filename,content_type", [("sample.exe", "application/octet-stream"), ("sample.svg", "image/svg+xml"), ("sample.zip", "application/zip")])
def test_unsupported_extensions_are_rejected(client, filename, content_type):
    response = upload(client, filename, b"not media", content_type)

    assert response.status_code == 400
    assert response.json()["code"] == "UNSUPPORTED_FILE"


def test_empty_upload_is_rejected(client):
    response = upload(client, "empty.jpg", b"", "image/jpeg")

    assert response.status_code == 400
    assert response.json()["code"] == "EMPTY_FILE"


def test_mismatched_declared_mime_is_rejected(client):
    response = upload(client, "sample.jpg", JPEG, "audio/mpeg")

    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_MEDIA_TYPE"


def test_malformed_content_is_rejected(client):
    response = upload(client, "not-really-a-png.png", b"<html>not an image</html>", "image/png")

    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_MEDIA_CONTENT"


def test_oversized_file_is_rejected_during_chunked_copy(client, monkeypatch):
    tiny_settings = Settings(("http://localhost:5173",), 8, 50, 200, 1024, 4)
    monkeypatch.setattr(routes, "settings", tiny_settings)

    response = upload(client, "large.jpg", JPEG, "image/jpeg")

    assert response.status_code == 413
    assert response.json()["code"] == "FILE_TOO_LARGE"


def test_file_at_the_exact_limit_is_not_rejected_for_size(client, monkeypatch):
    exact_limit_settings = Settings(("http://localhost:5173",), 8, 50, 200, 1024, 4)
    monkeypatch.setattr(routes, "settings", exact_limit_settings)
    monkeypatch.setattr(routes.model_service, "analyze", lambda _path, _media: None)

    response = upload(client, "exact.jpg", b"\xff\xd8\xff" + b"12345", "image/jpeg")

    # It passes the byte-limit gate and reaches the intentionally unsupported test modality result.
    assert response.status_code == 503


def test_original_filename_is_not_used_as_storage_path_and_temp_is_removed(client, monkeypatch):
    observed_path = None

    def inspect_then_return_none(temp_path, media):
        nonlocal observed_path
        observed_path = temp_path
        assert temp_path.exists()
        assert temp_path.name.startswith("aegis-")
        assert media.display_name == "evil.jpg"
        return None

    monkeypatch.setattr(routes.model_service, "analyze", inspect_then_return_none)
    response = upload(client, "../../evil.jpg", JPEG, "image/jpeg")

    assert response.status_code == 503
    assert observed_path is not None
    assert not observed_path.exists()


def test_exactly_one_media_file_is_required(client):
    response = client.post(
        "/api/analyze",
        files=[("media", ("one.jpg", JPEG, "image/jpeg")), ("media", ("two.jpg", JPEG, "image/jpeg"))],
    )

    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_UPLOAD"


def test_additional_file_field_is_rejected(client):
    response = client.post(
        "/api/analyze",
        files=[("media", ("one.jpg", JPEG, "image/jpeg")), ("other", ("two.png", PNG, "image/png"))],
    )

    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_UPLOAD"
