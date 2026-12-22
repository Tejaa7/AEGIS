"""Evaluate the current checkpoint on a separate image source."""

import os
import random
import json
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    roc_auc_score,
)
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, models, transforms


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = Path(os.environ.get(
    "AEGIS_EXTERNAL_IMAGE_DATASET",
    "/Users/sunill/Desktop/dataset/image/GAN Real vs Fake"
)).expanduser()
CHECKPOINT_PATH = Path(os.environ.get(
    "AEGIS_MODEL_CHECKPOINT",
    str(PROJECT_ROOT / "models/image/EfficientNet-B0/best_model.pth"),
)).expanduser()
RESULTS_DIR = PROJECT_ROOT / "results/image"
BATCH_SIZE = 32

checkpoint = torch.load(CHECKPOINT_PATH, map_location="cpu", weights_only=True)
class_names = checkpoint["class_names"]
image_size = int(checkpoint["image_size"])

full_dataset = datasets.ImageFolder(
    DATASET_DIR,
    transform=transforms.Compose([
        transforms.Resize((image_size, image_size)),
        transforms.ToTensor(),
        transforms.Normalize(
            [0.485, 0.456, 0.406],
            [0.229, 0.224, 0.225],
        ),
    ]),
)
if [name.upper() for name in full_dataset.classes] != class_names:
    raise ValueError(
        f"Checkpoint classes {class_names} do not match dataset classes "
        f"{full_dataset.classes}."
    )

# Match the deterministic held-out portion used by train_image.py.
indices_by_class = {class_id: [] for class_id in range(len(class_names))}
for index, (_, label) in enumerate(full_dataset.samples):
    indices_by_class[label].append(index)
split_rng = random.Random(43)
held_out_indices = []
for indices in indices_by_class.values():
    split_rng.shuffle(indices)
    validation_end = int(len(indices) * 0.70) + int(len(indices) * 0.15)
    held_out_indices.extend(indices[validation_end:])
dataset = Subset(full_dataset, held_out_indices)

device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
model = models.efficientnet_b0(weights=None)
model.classifier[1] = nn.Linear(model.classifier[1].in_features, len(class_names))
model.load_state_dict(checkpoint["model_state_dict"])
model.to(device).eval()

loader = DataLoader(dataset, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)
labels, predictions, probabilities = [], [], []
with torch.inference_mode():
    for images, batch_labels in loader:
        logits = model(images.to(device))
        probs = torch.softmax(logits, dim=1).cpu().numpy()
        labels.extend(batch_labels.numpy())
        predictions.extend(probs.argmax(axis=1))
        probabilities.extend(probs)

labels = np.asarray(labels)
predictions = np.asarray(predictions)
probabilities = np.asarray(probabilities)
cm = confusion_matrix(labels, predictions)

print(f"Dataset: {DATASET_DIR}")
print(f"Device: {device}")
print(f"Held-out images: {len(dataset)}; classes: {full_dataset.classes}")
print(f"Accuracy: {accuracy_score(labels, predictions):.4f}")
print(f"Balanced accuracy: {balanced_accuracy_score(labels, predictions):.4f}")
print(f"ROC-AUC: {roc_auc_score(labels, probabilities[:, 1]):.4f}")
print("Classification report:")
print(classification_report(labels, predictions, target_names=class_names, digits=4))
print("Confusion matrix (rows=true, columns=predicted):")
print(cm)

RESULTS_DIR.mkdir(parents=True, exist_ok=True)
np.savetxt(
    RESULTS_DIR / f"external_heldout_confusion_matrix_{CHECKPOINT_PATH.stem}.csv",
    cm,
    fmt="%d",
    delimiter=",",
)
metrics = {
    "checkpoint": str(CHECKPOINT_PATH),
    "images": int(len(dataset)),
    "accuracy": float(accuracy_score(labels, predictions)),
    "balanced_accuracy": float(balanced_accuracy_score(labels, predictions)),
    "roc_auc": float(roc_auc_score(labels, probabilities[:, 1])),
}
(RESULTS_DIR / f"external_heldout_metrics_{CHECKPOINT_PATH.stem}.json").write_text(
    json.dumps(metrics, indent=2) + "\n",
    encoding="utf-8",
)
