"""
Real Model Evaluation Script for Animal Species Classifier.

Computes actual Accuracy, Precision, Recall, F1-Score, and Confusion Matrix
from trained PyTorch model and dataset.
"""

import os
import json
import argparse
import logging
from typing import List, Tuple

import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from torchvision import transforms, models
from torchvision.datasets import ImageFolder
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

VALID_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.ppm', '.bmp', '.pgm', '.tif', '.tiff', '.webp')

def has_valid_images(data_dir: str) -> bool:
    if not os.path.exists(data_dir):
        return False
    for root, _, files in os.walk(data_dir):
        for f in files:
            if f.lower().endswith(VALID_EXTENSIONS):
                return True
    return False

def get_eval_transform():
    return transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])

def load_trained_model(model_path: str, num_classes: int, device: torch.device):
    model = models.mobilenet_v2(weights=None)
    in_features = model.classifier[1].in_features
    model.classifier[1] = nn.Linear(in_features, num_classes)
    
    state_dict = torch.load(model_path, map_location=device)
    model.load_state_dict(state_dict)
    model.to(device)
    model.eval()
    return model

def evaluate(data_dir: str = "ml/datasets/processed", model_dir: str = "backend/app/ml/model", batch_size: int = 16):
    if not os.path.exists(data_dir) or not has_valid_images(data_dir):
        alt_data = "ml/datasets/raw"
        if os.path.exists(alt_data) and has_valid_images(alt_data):
            data_dir = alt_data

    model_path = os.path.join(model_dir, "animal_classifier.pth")
    class_names_path = os.path.join(model_dir, "class_names.json")

    if not os.path.exists(model_path) or not os.path.exists(class_names_path):
        alt_model_dir = "ml/models"
        model_path = os.path.join(alt_model_dir, "animal_classifier.pth")
        class_names_path = os.path.join(alt_model_dir, "class_names.json")

    # Check for trained model weights
    if not os.path.exists(model_path) or not os.path.exists(class_names_path):
        logger.error(
            f"❌ Trained model file '{model_path}' or metadata '{class_names_path}' not found. "
            f"Please run 'python train.py' to train the model before evaluating."
        )
        return

    # Check for evaluation dataset
    if not has_valid_images(data_dir):
        logger.error(
            f"❌ No dataset images found in '{data_dir}'. "
            f"Please populate class subdirectories before running evaluation."
        )
        return

    with open(class_names_path, "r") as f:
        class_names = json.load(f)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info(f"Loading model checkpoint from '{model_path}' on {device}...")

    model = load_trained_model(model_path, len(class_names), device)
    eval_transform = get_eval_transform()

    dataset = ImageFolder(root=data_dir, transform=eval_transform)
    data_loader = DataLoader(dataset, batch_size=batch_size, shuffle=False, num_workers=0)

    y_true = []
    y_pred = []

    logger.info("Running real inference over evaluation dataset...")
    with torch.no_grad():
        for images, labels in data_loader:
            images = images.to(device)
            outputs = model(images)
            _, preds = torch.max(outputs, 1)

            y_true.extend(labels.cpu().numpy())
            y_pred.extend(preds.cpu().numpy())

    if len(y_true) == 0:
        logger.warning("No samples were evaluated.")
        return

    # Compute real evaluation metrics
    acc = accuracy_score(y_true, y_pred)
    precision, recall, f1, _ = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
    cm = confusion_matrix(y_true, y_pred)

    per_class_precision, per_class_recall, per_class_f1, per_class_support = precision_recall_fscore_support(
        y_true, y_pred, average=None, zero_division=0
    )

    print("\n" + "="*60)
    print("      REAL EVALUATION METRICS REPORT")
    print("="*60)
    print(f"  Total Samples Evaluated : {len(y_true)}")
    print(f"  Overall Accuracy        : {acc * 100:.2f}%")
    print(f"  Macro Precision         : {precision * 100:.2f}%")
    print(f"  Macro Recall            : {recall * 100:.2f}%")
    print(f"  Macro F1-Score          : {f1 * 100:.2f}%")
    print("-" * 60)

    print("\n--- PER-CLASS PERFORMANCE BREAKDOWN ---")
    print(f"{'Class Name':<15} | {'Precision':<10} | {'Recall':<10} | {'F1-Score':<10} | {'Support':<8}")
    print("-" * 60)
    for idx, name in enumerate(dataset.classes):
        p_val = per_class_precision[idx] if idx < len(per_class_precision) else 0.0
        r_val = per_class_recall[idx] if idx < len(per_class_recall) else 0.0
        f1_val = per_class_f1[idx] if idx < len(per_class_f1) else 0.0
        sup_val = per_class_support[idx] if idx < len(per_class_support) else 0
        print(f"{name:<15} | {p_val*100:6.2f}%    | {r_val*100:6.2f}%    | {f1_val*100:6.2f}%    | {sup_val:<8}")

    print("\n--- CONFUSION MATRIX ---")
    print("Rows: True Class | Columns: Predicted Class")
    header = "          " + "".join([f"{c[:6]:>8}" for c in dataset.classes])
    print(header)
    for idx, row in enumerate(cm):
        row_str = f"{dataset.classes[idx][:9]:<9} " + "".join([f"{val:8d}" for val in row])
        print(row_str)
    print("="*60 + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate Real Animal Species Classifier")
    parser.add_argument("--data-dir", type=str, default="ml/datasets/processed", help="Path to evaluation dataset")
    parser.add_argument("--model-dir", type=str, default="backend/app/ml/model", help="Path to models directory")
    args = parser.parse_args()

    evaluate(data_dir=args.data_dir, model_dir=args.model_dir)
