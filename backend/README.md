# AEGIS backend

FastAPI accepts and validates media uploads. Image uploads are analyzed by the
local EfficientNet-B0 checkpoint at
`models/image/EfficientNet-B0/best_model.pth`. The current trained model is for
the `FAKE` and `REAL` classes from the local face dataset. Video and audio adapters are not
implemented; the browser only offers images until those models exist.

## Run locally

From the repository root, install the Python requirements in the environment
you use to run the backend, then start the API:

```bash
python -m pip install -r backend/requirements.txt
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 5000 --reload
```

In another terminal, start the frontend from `frontend/`:

```bash
npm install
npm run dev -- --host 127.0.0.1
```

Set `VITE_API_BASE_URL=http://127.0.0.1:5000` in `frontend/.env` and restart
Vite after changing it. The API allows both `localhost:5173` and
`127.0.0.1:5173` by default. For other origins, set
`AEGIS_ALLOWED_ORIGINS` to a comma-separated list of explicit origins.

## API

- `GET /api/health` reports whether the image checkpoint file exists.
- `POST /api/analyze` accepts one `multipart/form-data` field named `media`.
  For images, it returns `prediction`, `confidence` (0 to 1), and `modality`.

Unsupported media returns `503 ANALYSIS_UNAVAILABLE`. Invalid uploads return a
compact error without exposing filesystem paths or stack traces. Uploads are
stored under generated temporary names and removed after processing.

The image model uses the transform defined in the training script and runs on
MPS when available, otherwise CPU. Keep the checkpoint in the repository's
`models/image/EfficientNet-B0/` directory; model artifacts are excluded from
Git, so they must be placed there separately on a fresh checkout.

## Model limitations

The classifier is trained for `FAKE`/`REAL` labels, so its predictions
are not proof of authenticity and may not generalize to other image sources.
The current training script now keeps train and validation samples separate;
retrain the checkpoint to produce validation metrics with that corrected split.
The backend does not claim video or audio support.
