# AEGIS model preparation

No trained models or checkpoints are included in this repository.

## Planned modality boundaries

- `models/image/`: EfficientNet-B0 image detector.
- `models/video/`: EfficientNet-B0 frame encoder plus Temporal Transformer video detector.
- `models/audio/`: ResNet-18 spectrogram-based audio detector.
- `models/inference/`: future adapters consumed by `backend/app/services/media_processing.py`.

## Training gate

Do not begin training until all of the following are complete:

1. Dataset licences and provenance are recorded in local dataset cards.
2. Each dataset manifest passes `scripts/validate_dataset_manifest.py`.
3. Split policy blocks source/identity/derivative leakage.
4. Preprocessing parameters and baseline metrics are approved and versioned.
5. Compute, checkpoint storage, privacy, and experiment-tracking policies are chosen.

When real inference is implemented, it must return predictions only from a loaded, evaluated model. It must not fall back to heuristic, random, or hardcoded `REAL`/`FAKE` values.
