# AEGIS dataset preparation

This directory contains **metadata and reproducibility assets only**. Do not commit media, extracted frames, spectrograms, model checkpoints, API keys, or accepted licence files to Git.

## Approved-source workflow

1. Review the source's licence, terms of use, privacy restrictions, citation requirements, and any access agreement.
2. Obtain the data manually using the source's approved process. Do not bypass registration, access controls, or redistribution restrictions.
3. Store original downloads outside Git in `data/raw/<dataset-id>/`.
4. Record version, retrieval date, licence acceptance evidence location, checksum where supplied, and intended use in a local dataset card based on `dataset_card_template.md`.
5. Produce a JSON Lines manifest at `data/manifests/<dataset-id>.jsonl` that conforms to `manifest.schema.json`.
6. Run `python scripts/validate_dataset_manifest.py data/manifests/<dataset-id>.jsonl` before preprocessing or training.

## Recommended initial datasets

- **Image/video:** FaceForensics++ (access application and terms acceptance required). Use official source identities to prevent source leakage across splits.
- **Video:** DFDC preview first; use the substantially larger full set only when storage, credentials, and licence requirements are approved.
- **Audio:** ASVspoof data and protocols. Preserve the official attack and speaker partitions; do not create a random split that leaks speakers or synthesis systems.

The registry in `dataset_registry.json` records access and suitability notes. It is not permission to download or redistribute any dataset.

## Split policy

Do not randomly split individual frames, clips, or audio excerpts. All derivatives of the same original identity/source recording must remain in one split. The minimum target is approximately 70% training, 15% validation, and 15% held-out test, stratified by label and dataset, but official challenge splits take priority.

The evaluation set must contain held-out identities, source recordings, and—where possible—unseen manipulation methods/codecs. Cross-dataset testing is required before reporting generalization claims.

## Preprocessing policy

See `preprocessing_spec.md`. Preserve raw data immutably, retain provenance in every manifest row, and write derived samples only to `data/processed/`. Extraction jobs must have duration, frame-count, resolution, and decode-time limits.
