"""Check the configured local face dataset layout without copying the media."""

import os
from pathlib import Path


DATASET_DIR = Path(os.environ.get(
    "AEGIS_IMAGE_DATASET",
    "/Users/sunill/Desktop/dataset/image/Real vs Fake Faces/8020"
)).expanduser()

for split in ("train", "valid", "test"):
    for class_name in ("fake", "real"):
        class_dir = DATASET_DIR / split / class_name
        if not class_dir.is_dir():
            raise FileNotFoundError(f"Missing dataset folder: {class_dir}")
        count = sum(1 for path in class_dir.iterdir() if path.is_file())
        print(f"{split}/{class_name}: {count} files")

print(f"Dataset is ready at {DATASET_DIR}")
