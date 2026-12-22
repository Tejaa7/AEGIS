# Model artifacts

The image API loads `image/EfficientNet-B0/best_model.pth` from this directory.
That checkpoint is local and ignored by Git because model files are large. A
fresh checkout must train or copy a compatible checkpoint into that path before
image analysis is available.

The expected checkpoint is produced by `scripts/training/train_image.py` and
contains an EfficientNet-B0 `model_state_dict`, `class_names` set to
`["FAKE", "REAL"]`, and an `image_size` value. Inference uses the same resize
and ImageNet normalization as evaluation in the training script.

Video and audio model directories are placeholders. Their model adapters and
training pipelines are not connected to the API.
