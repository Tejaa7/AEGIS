# AEGIS backend — Phase 1

FastAPI foundation for the AEGIS media-upload frontend. It validates one local upload and deliberately returns `503 ANALYSIS_UNAVAILABLE` for valid media until real model adapters are deployed. It never manufactures a detection result.

## Setup

From `backend/`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 5000
```

Set the frontend's `VITE_API_BASE_URL=http://localhost:5000`. Keep `VITE_USE_MOCK_API` unset or `false` to use this service.

## Endpoints

- `GET /api/health` returns `status: ok` and `analysis_available: false`.
- `POST /api/analyze` accepts exactly one `multipart/form-data` field named `media`.

Allowed types are JPG/JPEG, PNG, WEBP; MP4, AVI, MOV, MKV, WEBM; and MP3, WAV, M4A, AAC, OGG. Limits are image 10 MiB, audio 50 MiB, video 200 MiB. A valid upload currently receives:

```json
{
  "code": "ANALYSIS_UNAVAILABLE",
  "detail": "The analysis pipeline is not available yet. Please try again later.",
  "modality": "IMAGE"
}
```

with HTTP `503`. Invalid uploads return a compact `{ "code", "detail" }` response; no paths, stack traces, or internal errors are exposed.

## Tests

```powershell
pytest -q
```

## Security posture and limits

Frontend validation is not a security boundary. The server separately allowlists extensions and MIME declarations, applies content-signature checks, reads uploads in bounded chunks, enforces size as files are copied, uses server-controlled temporary names, and removes temporary files after every path.

Signature checks are a first gate, not proof that media is harmless or decodable. Before production, add a trusted isolated media parser/decoder, malware scanning policy where appropriate, process sandboxing, CPU/memory/time limits, and observability without recording media or sensitive filenames. Configure reverse-proxy request body limits and timeouts to match application limits.

Origins come from `AEGIS_ALLOWED_ORIGINS` and must be explicit. CORS is not authentication or authorization. A public deployment also needs authentication/authorization, rate limiting at the edge and application layer, abuse monitoring, HTTPS, a CSRF strategy if cookie authentication is introduced, and restrictive network egress. This API never fetches media URLs, avoiding an SSRF surface.

Run behind a reverse proxy with request-body limits, connection/read/write timeouts, per-client rate limits, and a bounded worker/concurrency configuration. Apply CPU, memory, execution-time, and queue-depth limits to any future decoding or inference workers; do not run untrusted media parsing in the web process.

Dependencies are bounded by major version in `requirements.txt`; use a lockfile and automated vulnerability scanning in production.

## Future AI integration

Implement a production `ModelService.analyze` adapter only after validated media is passed into an isolated processing worker:

- image: EfficientNet-B0
- video: EfficientNet-B0 plus Temporal Transformer
- audio: ResNet-18

Return a `prediction`, `confidence` (0–1), and `modality` only from a real model output. Add authenticated job IDs/queues for long-running video analysis rather than holding web requests open.
