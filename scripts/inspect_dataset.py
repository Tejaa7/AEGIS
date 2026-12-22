"""Print class counts for the configured local face dataset."""

import os
from pathlib import Path


DATASET_DIR = Path(os.environ.get(
    "AEGIS_IMAGE_DATASET",
    "/Users/sunill/Desktop/dataset/image/Real vs Fake Faces/8020"
)).expanduser()

for split in ("train", "valid", "test"):
    print(f"\n{split}:")
    for class_name in ("fake", "real"):
        class_dir = DATASET_DIR / split / class_name
        count = sum(1 for path in class_dir.iterdir() if path.is_file())
        print(f"  {class_name}: {count}")
