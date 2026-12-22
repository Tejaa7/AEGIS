import random
import os
import numpy as np
import torch
import torch.nn as nn
import matplotlib.pyplot as plt

from pathlib import Path
from tqdm import tqdm
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, transforms, models
from torchvision.models import EfficientNet_B0_Weights
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix
)

# ---------------- CONFIGURATION ----------------

BASE_DIR = Path(__file__).resolve().parents[2]

DATASET_DIR = Path(os.environ.get(
    "AEGIS_IMAGE_DATASET",
    "/Users/sunill/Desktop/dataset/image/Real vs Fake Faces/8020"
)).expanduser()
EXTERNAL_DATASET_DIR = Path(os.environ.get(
    "AEGIS_EXTERNAL_IMAGE_DATASET",
    "/Users/sunill/Desktop/dataset/image/GAN Real vs Fake"
)).expanduser()
TRAIN_DIR = DATASET_DIR / "train"
VALID_DIR = DATASET_DIR / "valid"
TEST_DIR = DATASET_DIR / "test"

MODEL_DIR = BASE_DIR / "models/image/EfficientNet-B0"
RESULT_DIR = BASE_DIR / "results/image"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
RESULT_DIR.mkdir(parents=True, exist_ok=True)

IMAGE_SIZE = 128
BATCH_SIZE = 32
EPOCHS = 3
CLASSIFIER_LEARNING_RATE = 0.0001
EARLY_STOPPING_PATIENCE = 2
MAX_EXTERNAL_TRAIN_PER_CLASS = 2500

SEED = 42

random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

# ---------------- DEVICE ----------------

DEVICE = torch.device(
    "mps" if torch.backends.mps.is_available() else "cpu"
)

print(f"Using device: {DEVICE}")

# ---------------- TRANSFORMS ----------------

train_transform = transforms.Compose([
    transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
    transforms.RandomHorizontalFlip(),
    transforms.ToTensor(),
    transforms.Normalize(
        [0.485, 0.456, 0.406],
        [0.229, 0.224, 0.225]
    )
])

eval_transform = transforms.Compose([
    transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(
        [0.485, 0.456, 0.406],
        [0.229, 0.224, 0.225]
    )
])

# ---------------- DATASETS ----------------

print("Loading datasets...")

train_dataset = datasets.ImageFolder(
    TRAIN_DIR,
    transform=train_transform
)

validation_dataset = datasets.ImageFolder(
    VALID_DIR,
    transform=eval_transform
)

test_dataset_full = datasets.ImageFolder(
    TEST_DIR,
    transform=eval_transform
)
external_train_view = datasets.ImageFolder(
    EXTERNAL_DATASET_DIR,
    transform=train_transform
)
external_eval_view = datasets.ImageFolder(
    EXTERNAL_DATASET_DIR,
    transform=eval_transform
)

class_names = [name.upper() for name in train_dataset.classes]
expected_classes = {"FAKE", "REAL"}
if set(class_names) != expected_classes:
    raise ValueError(
        f"Expected class folders fake and real, found {train_dataset.classes} "
        f"under {TRAIN_DIR}"
    )
if [name.upper() for name in validation_dataset.classes] != class_names:
    raise ValueError("Train and validation class folders do not match.")
if [name.upper() for name in test_dataset_full.classes] != class_names:
    raise ValueError("Train and test class folders do not match.")
if [name.upper() for name in external_train_view.classes] != class_names:
    raise ValueError(
        f"External classes {external_train_view.classes} do not match "
        f"training classes {class_names}."
    )

print("Classes:", class_names)

# Keep a deterministic 70/15/15 split of the second source. The held-out 15%
# remains out of gradient updates and is part of the final test set.
external_by_class = {class_id: [] for class_id in range(len(class_names))}
for index, (_, label) in enumerate(external_train_view.samples):
    external_by_class[label].append(index)

external_rng = random.Random(SEED + 1)
external_train_indices, external_validation_indices, external_test_indices = [], [], []
for indices in external_by_class.values():
    external_rng.shuffle(indices)
    train_end = int(len(indices) * 0.70)
    validation_end = train_end + int(len(indices) * 0.15)
    external_train_indices.extend(
        indices[:min(train_end, MAX_EXTERNAL_TRAIN_PER_CLASS)]
    )
    external_validation_indices.extend(indices[train_end:validation_end])
    external_test_indices.extend(indices[validation_end:])

external_train = Subset(external_train_view, external_train_indices)
external_validation = Subset(external_eval_view, external_validation_indices)
external_test = Subset(external_eval_view, external_test_indices)
train_dataset = torch.utils.data.ConcatDataset([train_dataset, external_train])
validation_dataset = torch.utils.data.ConcatDataset([
    validation_dataset,
    external_validation,
])
test_dataset = torch.utils.data.ConcatDataset([test_dataset_full, external_test])

print("Training samples:", len(train_dataset))
print("Validation samples:", len(validation_dataset))
print("Testing samples:", len(test_dataset))

# ---------------- DATA LOADERS ----------------

train_loader = DataLoader(
    train_dataset,
    batch_size=BATCH_SIZE,
    shuffle=True,
    num_workers=0
)

validation_loader = DataLoader(
    validation_dataset,
    batch_size=BATCH_SIZE,
    shuffle=False,
    num_workers=0
)

test_loader = DataLoader(
    test_dataset,
    batch_size=BATCH_SIZE,
    shuffle=False,
    num_workers=0
)

# ---------------- MODEL ----------------

print("Loading EfficientNet-B0...")

weights = EfficientNet_B0_Weights.DEFAULT

model = models.efficientnet_b0(weights=weights)

# Freeze the feature extractor for this first multi-source run. It isolates
# the value of broader training data and keeps CPU training manageable.
for parameter in model.features.parameters():
    parameter.requires_grad = False

input_features = model.classifier[1].in_features

model.classifier[1] = nn.Linear(input_features, 2)

starting_checkpoint = MODEL_DIR / "best_model.pth"
if starting_checkpoint.is_file():
    initial_state = torch.load(
        starting_checkpoint,
        map_location="cpu",
        weights_only=True,
    )
    model.load_state_dict(initial_state["model_state_dict"])
    print(f"Starting from existing checkpoint: {starting_checkpoint}")

model = model.to(DEVICE)

criterion = nn.CrossEntropyLoss()

optimizer = torch.optim.Adam(
    model.classifier.parameters(),
    lr=CLASSIFIER_LEARNING_RATE,
)

# ---------------- VALIDATION FUNCTION ----------------

def evaluate(model, loader):

    model.eval()

    all_predictions = []
    all_labels = []

    with torch.no_grad():

        for images, labels in loader:

            images = images.to(DEVICE)
            labels = labels.to(DEVICE)

            outputs = model(images)
            predictions = outputs.argmax(dim=1)

            all_predictions.extend(predictions.cpu().numpy())
            all_labels.extend(labels.cpu().numpy())

    return float(100 * balanced_accuracy_score(all_labels, all_predictions))


# ---------------- TRAINING ----------------

best_accuracy = 0
epochs_without_improvement = 0

for epoch in range(EPOCHS):

    model.train()

    # Keep the frozen EfficientNet feature extractor in evaluation mode.
    model.features.eval()

    model.classifier.train()

    total_loss = 0
    correct = 0
    total = 0

    progress = tqdm(
        train_loader,
        desc=f"Epoch {epoch + 1}/{EPOCHS}"
    )

    for images, labels in progress:

        images = images.to(DEVICE)
        labels = labels.to(DEVICE)

        optimizer.zero_grad()

        outputs = model(images)
        loss = criterion(outputs, labels)

        loss.backward()
        optimizer.step()

        total_loss += loss.item()

        predictions = outputs.argmax(dim=1)

        correct += (predictions == labels).sum().item()
        total += labels.size(0)

        progress.set_postfix(
            loss=f"{loss.item():.4f}",
            accuracy=f"{100 * correct / total:.2f}%"
        )

    train_accuracy = 100 * correct / total
    validation_accuracy = evaluate(model, validation_loader)

    print(f"\nTraining Accuracy: {train_accuracy:.2f}%")
    print(f"Validation Balanced Accuracy: {validation_accuracy:.2f}%")

    if validation_accuracy > best_accuracy:

        best_accuracy = validation_accuracy

        torch.save({
            "model_state_dict": model.state_dict(),
            "class_names": class_names,
            "image_size": IMAGE_SIZE,
            "best_val_balanced_accuracy": float(best_accuracy),
            "training_sources": [str(DATASET_DIR), str(EXTERNAL_DATASET_DIR)],
        }, MODEL_DIR / "best_model.pth")

        print("Best model checkpoint saved!")
        epochs_without_improvement = 0
    else:
        epochs_without_improvement += 1
        if epochs_without_improvement >= EARLY_STOPPING_PATIENCE:
            print("Early stopping: validation accuracy did not improve.")
            break

# ---------------- TESTING ----------------

print("\nEvaluating on test dataset...")

checkpoint = torch.load(
    MODEL_DIR / "best_model.pth",
    map_location=DEVICE,
    weights_only=True
)

model.load_state_dict(checkpoint["model_state_dict"])

model.eval()

all_predictions = []
all_labels = []

with torch.no_grad():

    for images, labels in tqdm(test_loader, desc="Testing"):

        images = images.to(DEVICE)

        outputs = model(images)
        predictions = outputs.argmax(dim=1)

        all_predictions.extend(predictions.cpu().numpy())
        all_labels.extend(labels.numpy())

test_accuracy = accuracy_score(
    all_labels,
    all_predictions
)

print("\nTEST ACCURACY:", f"{test_accuracy * 100:.2f}%")
print("TEST BALANCED ACCURACY:", f"{balanced_accuracy_score(all_labels, all_predictions) * 100:.2f}%")

primary_test_count = len(test_dataset_full)
test_sources = {
    "8020 held-out test": (all_labels[:primary_test_count], all_predictions[:primary_test_count]),
    "GAN Real vs Fake held-out": (all_labels[primary_test_count:], all_predictions[primary_test_count:]),
}
for source_name, (source_labels, source_predictions) in test_sources.items():
    print(f"\n{source_name} accuracy:", f"{accuracy_score(source_labels, source_predictions) * 100:.2f}%")
    print(
        f"{source_name} balanced accuracy:",
        f"{balanced_accuracy_score(source_labels, source_predictions) * 100:.2f}%",
    )

print("\nClassification Report:")

print(classification_report(
    all_labels,
    all_predictions,
    target_names=class_names
))

# ---------------- CONFUSION MATRIX ----------------

cm = confusion_matrix(all_labels, all_predictions)

plt.figure(figsize=(6, 5))
plt.imshow(cm)
plt.title("EfficientNet-B0 Confusion Matrix")
plt.xlabel("Predicted")
plt.ylabel("Actual")
plt.xticks(range(2), class_names)
plt.yticks(range(2), class_names)

for i in range(2):
    for j in range(2):
        plt.text(j, i, cm[i, j], ha="center", va="center")

plt.tight_layout()
plt.savefig(RESULT_DIR / "confusion_matrix.png")
plt.close()

print("\nTraining completed!")
print("Model saved:", MODEL_DIR / "best_model.pth")
print("Results saved:", RESULT_DIR)
