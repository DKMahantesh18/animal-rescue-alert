"""
Real MobileNetV2 Transfer Learning Training Script for Animal Classification & Binary Injury Detection.

Classes: Dog, Cat, Cow, Bird, Monkey, Other
Loads images from: ml/datasets/processed/ or ml/datasets/raw/
Saves trained model to: backend/app/ml/model/animal_classifier.pth and ml/models/animal_classifier.pth
Saves class names to: backend/app/ml/model/class_names.json and ml/models/class_names.json
"""

import os
import json
import argparse
import logging
from typing import List, Tuple

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, random_split
from torchvision import transforms, models
from torchvision.datasets import ImageFolder
from PIL import Image

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

TARGET_CLASSES = ["Dog", "Cat", "Cow", "Bird", "Monkey", "Other"]
VALID_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.ppm', '.bmp', '.pgm', '.tif', '.tiff', '.webp')

def has_valid_images(data_dir: str) -> bool:
    if not os.path.exists(data_dir):
        return False
    for root, _, files in os.walk(data_dir):
        for f in files:
            if f.lower().endswith(VALID_EXTENSIONS):
                return True
    return False

def get_data_transforms():
    train_transform = transforms.Compose([
        transforms.Resize((256, 256)),
        transforms.RandomResizedCrop(224, scale=(0.8, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomRotation(15),
        transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])

    eval_transform = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])

    return train_transform, eval_transform

class TransformedSubset(torch.utils.data.Dataset):
    def __init__(self, subset, transform=None):
        self.subset = subset
        self.transform = transform

    def __getitem__(self, index):
        x, y = self.subset[index]
        if self.transform and isinstance(x, Image.Image):
            x = self.transform(x)
        return x, y

    def __len__(self):
        return len(self.subset)

def prepare_data(data_dir: str, val_split: float = 0.2, test_split: float = 0.1, batch_size: int = 16):
    train_transform, eval_transform = get_data_transforms()

    base_dataset = ImageFolder(root=data_dir, transform=lambda img: img.convert('RGB'))
    class_names = base_dataset.classes

    logger.info(f"Discovered dataset classes: {class_names}")

    total_size = len(base_dataset)
    test_size = int(total_size * test_split)
    val_size = int(total_size * val_split)
    train_size = total_size - val_size - test_size

    train_subset, val_subset, test_subset = random_split(
        base_dataset,
        [train_size, val_size, test_size],
        generator=torch.Generator().manual_seed(42)
    )

    train_dataset = TransformedSubset(train_subset, transform=train_transform)
    val_dataset = TransformedSubset(val_subset, transform=eval_transform)
    test_dataset = TransformedSubset(test_subset, transform=eval_transform)

    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(test_dataset, batch_size=batch_size, shuffle=False, num_workers=0)

    return train_loader, val_loader, test_loader, class_names

import ssl
try:
    ssl._create_default_https_context = ssl._create_unverified_context
except Exception:
    pass

def build_mobilenet_v2(num_classes: int):
    try:
        model = models.mobilenet_v2(pretrained=True)
        # Freeze lower feature extraction layers, keep higher layers trainable for fine-tuning
        for param in model.features[:-3].parameters():
            param.requires_grad = False
        for param in model.features[-3:].parameters():
            param.requires_grad = True
    except Exception as e:
        logger.warning(f"Could not load pretrained weights for MobileNetV2 ({e}). Initializing architecture.")
        model = models.mobilenet_v2(weights=None)

    in_features = model.classifier[1].in_features
    model.classifier[1] = nn.Linear(in_features, num_classes)
    return model

def train(
    data_dir: str = "ml/datasets/processed",
    model_dir: str = "backend/app/ml/model",
    epochs: int = 10,
    batch_size: int = 16,
    lr: float = 0.001,
    val_split: float = 0.2,
    test_split: float = 0.1
):
    if not has_valid_images(data_dir):
        alt_dir = "ml/datasets/raw"
        if has_valid_images(alt_dir):
            data_dir = alt_dir
        else:
            logger.error(
                f"❌ No image files found in '{data_dir}' or '{alt_dir}'. "
                f"Please run 'python ml/download_roboflow.py' and 'python ml/combine_datasets.py' before training."
            )
            return

    os.makedirs(model_dir, exist_ok=True)
    alt_model_dir = "ml/models"
    os.makedirs(alt_model_dir, exist_ok=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info(f"Using device: {device}")

    train_loader, val_loader, test_loader, class_names = prepare_data(
        data_dir, val_split, test_split, batch_size
    )

    model = build_mobilenet_v2(len(class_names)).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(filter(lambda p: p.requires_grad, model.parameters()), lr=lr)

    best_val_acc = 0.0
    primary_model_path = os.path.join(model_dir, "animal_classifier.pth")
    secondary_model_path = os.path.join(alt_model_dir, "animal_classifier.pth")

    logger.info("Starting PyTorch training loop...")
    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        correct_train = 0
        total_train = 0

        for images, labels in train_loader:
            images, labels = images.to(device), labels.to(device)
            optimizer.zero_grad()
            outputs = model(images)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()

            running_loss += loss.item() * images.size(0)
            _, preds = torch.max(outputs, 1)
            correct_train += (preds == labels).sum().item()
            total_train += labels.size(0)

        epoch_train_loss = running_loss / total_train if total_train > 0 else 0
        epoch_train_acc = correct_train / total_train if total_train > 0 else 0

        model.eval()
        val_loss = 0.0
        correct_val = 0
        total_val = 0

        with torch.no_grad():
            for images, labels in val_loader:
                images, labels = images.to(device), labels.to(device)
                outputs = model(images)
                loss = criterion(outputs, labels)

                val_loss += loss.item() * images.size(0)
                _, preds = torch.max(outputs, 1)
                correct_val += (preds == labels).sum().item()
                total_val += labels.size(0)

        epoch_val_loss = val_loss / total_val if total_val > 0 else 0
        epoch_val_acc = correct_val / total_val if total_val > 0 else 0

        logger.info(
            f"Epoch [{epoch:02d}/{epochs:02d}] - "
            f"Train Loss: {epoch_train_loss:.4f}, Train Acc: {epoch_train_acc*100:.2f}% | "
            f"Val Loss: {epoch_val_loss:.4f}, Val Acc: {epoch_val_acc*100:.2f}%"
        )

        if epoch_val_acc >= best_val_acc:
            best_val_acc = epoch_val_acc
            torch.save(model.state_dict(), primary_model_path)
            torch.save(model.state_dict(), secondary_model_path)
            logger.info(f"  --> Saved new best checkpoint to {primary_model_path}")

    # Save class names metadata
    for d in [model_dir, alt_model_dir]:
        with open(os.path.join(d, "class_names.json"), "w") as f:
            json.dump(class_names, f, indent=2)

    logger.info("Training complete!")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train Animal Species & Binary Injury Detector")
    parser.add_argument("--data-dir", type=str, default="ml/datasets/processed", help="Path to dataset")
    parser.add_argument("--model-dir", type=str, default="backend/app/ml/model", help="Path to backend model directory")
    parser.add_argument("--epochs", type=int, default=10, help="Number of training epochs")
    parser.add_argument("--batch-size", type=int, default=16, help="Batch size")
    parser.add_argument("--lr", type=float, default=0.001, help="Learning rate")
    args = parser.parse_args()

    train(
        data_dir=args.data_dir,
        model_dir=args.model_dir,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr
    )
