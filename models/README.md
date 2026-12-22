# AEGIS model artifacts

The current image API loads the versioned EfficientNet-B0 checkpoint from
`models/image/EfficientNet-B0/best_model.pth`. The version-1 image checkpoint is
included in Git, so a fresh checkout can run image inference after installing
the backend dependencies. Other model checkpoints remain ignored by Git.

## Image model

The training code is `scripts/training/train_image.py`. It uses the local
real/fake face collection and the separate GAN real/fake collection, then saves
the checkpoint with `FAKE` and `REAL` classes and its image size. Evaluation
scripts are in `scripts/`; aggregate held-out metrics are recorded under
`results/image/`.

Dataset provenance, licence, and split policies should be documented using
`data/dataset_card_template.md` and the requirements in `data/README.md`. The
current external collection is held out by image because source or generator
IDs are not available, so it does not establish performance on an unseen
generator.

## Other modalities

- `models/video/`: planned EfficientNet-B0 frame encoder plus Temporal Transformer.
- `models/audio/`: planned ResNet-18 spectrogram detector.
- `models/inference/`: future adapters consumed by the backend media service.

Video and audio models are not connected to the API yet. Inference must return
predictions from a loaded, evaluated model and must not fall back to heuristics,
random values, or hardcoded labels.
