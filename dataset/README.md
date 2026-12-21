# Local dataset upload area

Upload datasets by modality only:

- `dataset/image/` — image datasets and image metadata.
- `dataset/video/` — video datasets and video metadata.
- `dataset/audio/` — audio datasets and audio metadata.

Do not mix derived train/validation/test copies across these folders. Before preprocessing, create a manifest under `data/manifests/` and run:

```powershell
python scripts/validate_dataset_manifest.py data/manifests/<dataset-id>.jsonl
```

Dataset media is intentionally ignored by Git. Keep each source's licence, provenance, and split information in its dataset card; see `data/dataset_card_template.md`.
