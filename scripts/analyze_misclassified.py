import torch
import os
import torch.nn as nn
from torchvision import datasets, transforms, models
from torch.utils.data import DataLoader
from pathlib import Path
from PIL import Image
import matplotlib.pyplot as plt
import csv

# ---------------------------------
# 1. Paths and configuration
# ---------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATASET_DIR = Path(os.environ.get(
    "AEGIS_IMAGE_DATASET",
    "/Users/sunill/Desktop/dataset/image/Real vs Fake Faces/8020"
)).expanduser()
TEST_DIR = DATASET_DIR / "test"

CHECKPOINT_PATH = (
    PROJECT_ROOT / "models/image/EfficientNet-B0/best_model.pth"
)

OUTPUT_DIR = PROJECT_ROOT / "results/image/misclassified"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

BATCH_SIZE = 32
MAX_IMAGES = 20

DEVICE = torch.device(
    "mps" if torch.backends.mps.is_available() else "cpu"
)

print("Using device:", DEVICE)

# ---------------------------------
# 2. Load checkpoint
# ---------------------------------

checkpoint = torch.load(
    CHECKPOINT_PATH,
    map_location="cpu",
    weights_only=True
)

class_names = checkpoint["class_names"]
image_size = checkpoint["image_size"]

# ---------------------------------
# 3. Load model
# ---------------------------------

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

# ---------------------------------
# 4. Image transformations
# ---------------------------------

transform = transforms.Compose([
    transforms.Resize((image_size, image_size)),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225]
    )
])

# ---------------------------------
# 5. Load test dataset
# ---------------------------------

dataset = datasets.ImageFolder(
    root=TEST_DIR,
    transform=transform
)
if [name.upper() for name in dataset.classes] != class_names:
    raise ValueError(
        f"Checkpoint classes {class_names} do not match dataset classes "
        f"{dataset.classes}. Train the model on this dataset first."
    )

loader = DataLoader(
    dataset,
    batch_size=BATCH_SIZE,
    shuffle=False,
    num_workers=0
)

# ---------------------------------
# 6. Find misclassified images
# ---------------------------------

fake_as_real = []
real_as_fake = []

all_errors = []

print("\nAnalyzing test dataset...\n")

with torch.inference_mode():

    for batch_index, (images, labels) in enumerate(loader):

        images = images.to(DEVICE)

        outputs = model(images)

        probabilities = torch.softmax(outputs, dim=1)

        predictions = torch.argmax(probabilities, dim=1)

        predictions = predictions.cpu().numpy()
        probabilities = probabilities.cpu().numpy()
        labels = labels.numpy()

        start_index = batch_index * BATCH_SIZE

        for i in range(len(labels)):

            actual = int(labels[i])
            predicted = int(predictions[i])

            if actual == predicted:
                continue

            image_path, _ = dataset.samples[start_index + i]

            confidence = float(probabilities[i][predicted])

            record = {
                "path": image_path,
                "actual": class_names[actual],
                "predicted": class_names[predicted],
                "confidence": confidence
            }

            all_errors.append(record)

            if actual == 0 and predicted == 1:
                fake_as_real.append(record)

            elif actual == 1 and predicted == 0:
                real_as_fake.append(record)

        if (batch_index + 1) % 250 == 0:
            print(
                f"Processed: "
                f"{min((batch_index + 1) * BATCH_SIZE, len(dataset))}"
                f"/{len(dataset)}"
            )

# ---------------------------------
# 7. Display error counts
# ---------------------------------

print("\n========== MISCLASSIFICATION SUMMARY ==========")

print("FAKE predicted as REAL:", len(fake_as_real))
print("REAL predicted as FAKE:", len(real_as_fake))
print("Total errors:", len(all_errors))

# ---------------------------------
# 8. Save CSV report
# ---------------------------------

csv_path = OUTPUT_DIR / "misclassified_report.csv"

with open(csv_path, "w", newline="") as file:

    writer = csv.DictWriter(
        file,
        fieldnames=[
            "path",
            "actual",
            "predicted",
            "confidence"
        ]
    )

    writer.writeheader()

    for record in all_errors:
        writer.writerow(record)

print("\nCSV report saved:", csv_path)

# ---------------------------------
# 9. Generate image grids
# ---------------------------------

def create_image_grid(records, title, filename):

    selected = records[:MAX_IMAGES]

    if not selected:
        print("No images found for:", title)
        return

    fig, axes = plt.subplots(4, 5, figsize=(15, 12))

    axes = axes.flatten()

    for index, ax in enumerate(axes):

        ax.axis("off")

        if index >= len(selected):
            continue

        record = selected[index]

        image = Image.open(record["path"]).convert("RGB")

        ax.imshow(image)

        ax.set_title(
            f"Actual: {record['actual']}\n"
            f"Predicted: {record['predicted']}\n"
            f"Confidence: {record['confidence'] * 100:.1f}%",
            fontsize=8
        )

    fig.suptitle(title, fontsize=16)

    plt.tight_layout()

    save_path = OUTPUT_DIR / filename

    plt.savefig(save_path, dpi=200)

    plt.close()

    print("Saved:", save_path)


# ---------------------------------
# 10. Create both visual reports
# ---------------------------------

create_image_grid(
    fake_as_real,
    "FAKE Images Predicted as REAL",
    "fake_predicted_real.png"
)

create_image_grid(
    real_as_fake,
    "REAL Images Predicted as FAKE",
    "real_predicted_fake.png"
)

print("\nMisclassification analysis completed!")
