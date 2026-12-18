# AEGIS preprocessing specification

## General controls

- Retain originals read-only and create derivatives separately.
- Reject corrupt/undecodable samples and record exclusions, never silently relabel them.
- Use server-controlled output names based on `sample_id`, never source filenames.
- Preserve source, identity, manipulation-method, codec, and split metadata.
- Do all split assignment before derivative extraction.

## Image pipeline — EfficientNet-B0

1. Decode with a pinned, trusted image library in an isolated worker.
2. Validate dimensions and reject decompression-bomb candidates.
3. Detect/crop the face only when a face-detection policy is chosen; record failures rather than dropping them silently.
4. Resize consistently (initial baseline: 224 x 224), normalize using the selected pretrained checkpoint's documented parameters, and retain no augmentation in validation/test.
5. Apply training-only augmentations conservatively; never allow augmentation to cross the split boundary.

## Video pipeline — EfficientNet-B0 plus Temporal Transformer

1. Decode in an isolated worker with maximum duration, resolution, frame count, and wall-clock limits.
2. Sample a fixed, documented number of temporally distributed frames per source video.
3. Apply the image pipeline per frame and retain video/source identifiers.
4. Feed per-frame EfficientNet-B0 embeddings into a Temporal Transformer.
5. Evaluate at video level, not as independent frame-level samples.

## Audio pipeline — ResNet-18

1. Decode in an isolated worker with maximum duration, sample rate, channel count, and wall-clock limits.
2. Convert to a documented mono sample rate (baseline decision required before training) without overwriting raw audio.
3. Generate log-Mel spectrograms using fixed window, hop, Mel-bin, and duration/padding parameters.
4. Use only training-set normalization statistics; validation and test must use those frozen values.

## Required evaluation outputs

For every modality report accuracy, precision, recall, F1, ROC-AUC, PR-AUC, confusion matrix, confidence intervals where feasible, per-dataset results, and cross-dataset results. For audio, also report EER/min-tDCF if aligned with the selected ASVspoof protocol.
