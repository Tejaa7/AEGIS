import torch
import os
import torch.nn as nn
from torchvision import datasets, transforms, models
from torch.utils.data import DataLoader
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    accuracy_score,
    balanced_accuracy_score,
    roc_auc_score
)
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from pathlib import Path

# -----------------------------
# 1. Project paths
# -----------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATASET_DIR = Path(os.environ.get(
    "AEGIS_IMAGE_DATASET",
    "/Users/sunill/Desktop/dataset/image/Real vs Fake Faces/8020"
)).expanduser()
TEST_DIR = DATASET_DIR / "test"

CHECKPOINT_PATH = (
    PROJECT_ROOT / "models" / "image" /
    "EfficientNet-B0" / "best_model.pth"
)

RESULTS_DIR = PROJECT_ROOT / "results" / "image"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# -----------------------------
# 2. Configuration
# -----------------------------

BATCH_SIZE = 32

DEVICE = torch.device(
    "mps" if torch.backends.mps.is_available() else "cpu"
)

print("Using device:", DEVICE)

# -----------------------------
# 3. Load checkpoint
# -----------------------------

checkpoint = torch.load(
    CHECKPOINT_PATH,
    map_location="cpu",
    weights_only=True
)

class_names = checkpoint["class_names"]
image_size = checkpoint["image_size"]

print("Classes:", class_names)
print("Image size:", image_size)

# -----------------------------
# 4. Build model
# -----------------------------

model = models.efficientnet_b0(weights=None)

input_features = model.classifier[1].in_features

model.classifier[1] = nn.Linear(
    input_features,
    len(class_names)
)

model.load_state_dict(checkpoint["model_state_dict"])

model = model.to(DEVICE)
model.eval()

print("Model loaded successfully!")

# -----------------------------
# 5. Image transformations
# -----------------------------

transform = transforms.Compose([
    transforms.Resize((image_size, image_size)),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225]
    )
])

# -----------------------------
# 6. Load FULL test dataset
# -----------------------------

test_dataset = datasets.ImageFolder(
    root=TEST_DIR,
    transform=transform
)

print("\nTotal test images:", len(test_dataset))
print("Dataset classes:", test_dataset.classes)
if [name.upper() for name in test_dataset.classes] != class_names:
    raise ValueError(
        f"Checkpoint classes {class_names} do not match dataset classes "
        f"{test_dataset.classes}. Train the model on this dataset first."
    )

test_loader = DataLoader(
    test_dataset,
    batch_size=BATCH_SIZE,
    shuffle=False,
    num_workers=0
)

# -----------------------------
# 7. Evaluate model
# -----------------------------

all_labels = []
all_predictions = []
all_probabilities = []

print("\nStarting full test evaluation...\n")

with torch.inference_mode():

    for batch_index, (images, labels) in enumerate(test_loader):

        images = images.to(DEVICE)

        outputs = model(images)

        probabilities = torch.softmax(outputs, dim=1)

        predictions = torch.argmax(probabilities, dim=1)

        all_labels.extend(labels.numpy())
        all_predictions.extend(predictions.cpu().numpy())
        all_probabilities.extend(probabilities.cpu().numpy())

        if (batch_index + 1) % 250 == 0:
            print(
                f"Processed: "
                f"{(batch_index + 1) * BATCH_SIZE}/"
                f"{len(test_dataset)} images"
            )

# -----------------------------
# 8. Calculate metrics
# -----------------------------

all_labels = np.array(all_labels)
all_predictions = np.array(all_predictions)
all_probabilities = np.array(all_probabilities)

accuracy = accuracy_score(all_labels, all_predictions)

balanced_accuracy = balanced_accuracy_score(
    all_labels,
    all_predictions
)

roc_auc = roc_auc_score(
    all_labels,
    all_probabilities[:, 1]
)

print("\n========== FINAL RESULTS ==========")

print(f"Total images: {len(all_labels)}")
print(f"Accuracy: {accuracy * 100:.2f}%")
print(f"Balanced Accuracy: {balanced_accuracy * 100:.2f}%")
print(f"ROC-AUC: {roc_auc:.4f}")

print("\nClassification Report:\n")

print(
    classification_report(
        all_labels,
        all_predictions,
        target_names=class_names,
        digits=4
    )
)

# -----------------------------
# 9. Confusion matrix
# -----------------------------

cm = confusion_matrix(
    all_labels,
    all_predictions
)

print("Confusion Matrix:")
print(cm)

plt.figure(figsize=(7, 5))

sns.heatmap(
    cm,
    annot=True,
    fmt="d",
    cmap="Blues",
    xticklabels=class_names,
    yticklabels=class_names
)

plt.xlabel("Predicted Label")
plt.ylabel("Actual Label")
plt.title("AEGIS - Full Test Dataset Confusion Matrix")

plt.tight_layout()

plt.savefig(
    RESULTS_DIR / "full_test_confusion_matrix.png",
    dpi=300
)

plt.close()

print("\nConfusion matrix saved successfully!")

print("\nFull evaluation completed!")
