import torch
import os
from pathlib import Path
from PIL import Image
from torchvision import models, transforms

BASE_DIR = Path(__file__).resolve().parents[1]

MODEL_PATH = (
    BASE_DIR /
    "models/image/EfficientNet-B0/best_model.pth"
)

DATASET_DIR = Path(os.environ.get(
    "AEGIS_IMAGE_DATASET",
    "/Users/sunill/Desktop/dataset/image/Real vs Fake Faces/8020"
)).expanduser()
TEST_DIR = DATASET_DIR / "test"

DEVICE = torch.device(
    "mps" if torch.backends.mps.is_available() else "cpu"
)

# Load checkpoint
checkpoint = torch.load(
    MODEL_PATH,
    map_location="cpu",
    weights_only=True
)

class_names = checkpoint["class_names"]
image_size = checkpoint["image_size"]

# Reconstruct model
model = models.efficientnet_b0(weights=None)

model.classifier[1] = torch.nn.Linear(
    model.classifier[1].in_features,
    len(class_names)
)

model.load_state_dict(checkpoint["model_state_dict"])

model.to(DEVICE)
model.eval()

# Same preprocessing as inference
transform = transforms.Compose([
    transforms.Resize((image_size, image_size)),
    transforms.ToTensor(),
    transforms.Normalize(
        [0.485, 0.456, 0.406],
        [0.229, 0.224, 0.225]
    )
])

# Select one image from each class
for class_name in class_names:

    image_dir = TEST_DIR / class_name.lower()

    image_path = next(image_dir.glob("*"))

    image = Image.open(image_path).convert("RGB")

    tensor = transform(image).unsqueeze(0).to(DEVICE)

    with torch.inference_mode():

        logits = model(tensor)

        probabilities = torch.softmax(logits, dim=1)[0]

    print("\nImage:", image_path.name)
    print("Actual class:", class_name)

    for index, label in enumerate(class_names):

        print(
            f"{label}: "
            f"{probabilities[index].item() * 100:.2f}%"
        )

    prediction = class_names[probabilities.argmax().item()]

    print("Predicted class:", prediction)
