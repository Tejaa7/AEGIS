# AEGIS

AEGIS is a media analysis app. The current working inference path accepts JPG,
JPEG, PNG, and WEBP images and uses the local EfficientNet-B0 checkpoint to
classify the `FAKE` and `REAL` classes. Video and audio are not yet
connected to trained models.

## Run the app locally

Install dependencies in the Python environment used by the backend:

```bash
python -m pip install -r backend/requirements.txt
```

Start the backend from the repository root:

```bash
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 5000 --reload
```

Start the frontend in another terminal:

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1
```

Open the URL Vite prints, usually `http://127.0.0.1:5173/`. The frontend uses
`frontend/.env` for `VITE_API_BASE_URL`; restart Vite after changing it.

Image inference uses the included checkpoint at
`models/image/EfficientNet-B0/best_model.pth`. Training datasets stay local and
are needed only to retrain the model. See
[`backend/README.md`](backend/README.md) for API and model details.

## Train the image model

Image training combines the local real/fake face data at
`~/Desktop/dataset/image/Real vs Fake Faces/8020` with the separate collection
at `~/Desktop/dataset/image/GAN Real vs Fake`. It starts from the current
checkpoint, trains the classifier head on both sources, uses validation balanced
accuracy for checkpoint selection, and reserves 15% of the second collection
for held-out evaluation. To use other copies, set
`AEGIS_IMAGE_DATASET` and `AEGIS_EXTERNAL_IMAGE_DATASET` to their roots. Train
with:

```bash
python scripts/training/train_image.py
```

The trained checkpoint keeps the app's `FAKE` and `REAL` class labels. The
second collection's held-out results are reported separately from the original
dataset test split.
