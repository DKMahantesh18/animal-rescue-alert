"""
Retraining Pipeline for Sanitized 12 Domestic Animal Dataset using PyTorch MobileNetV2.

Features:
- Trained on 1,800 100% unique source images (150 per class).
- Zero data leakage: split 80% train (1440), 10% val (180), 10% test (180).
- Pure-Python metrics calculation (precision, recall, F1, confusion matrix).
- Saves candidate checkpoint to: ml/models/animal_classifier_sanitized_candidate.pth
- Saves evaluation report to: ml/candidate_evaluation_report.json
"""

import os
import sys
import json
import logging
import random
from typing import List, Dict, Any, Tuple

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, random_split, Dataset
from torchvision import transforms, models
from torchvision.datasets import ImageFolder
from PIL import Image

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

SEED = 42
random.seed(SEED)
torch.manual_seed(SEED)

class TransformedSubset(Dataset):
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

def get_transforms():
    train_transform = transforms.Compose([
        transforms.Resize((256, 256)),
        transforms.RandomResizedCrop(224, scale=(0.8, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomRotation(12),
        transforms.ColorJitter(brightness=0.1, contrast=0.1, saturation=0.1),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])

    eval_transform = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])

    return train_transform, eval_transform

def build_model(num_classes: int) -> nn.Module:
    model = models.mobilenet_v2(weights=models.MobileNet_V2_Weights.DEFAULT)
    # Freeze lower feature extraction layers, keep higher feature layers & classifier trainable
    for param in model.features[:-4].parameters():
        param.requires_grad = False
    for param in model.features[-4:].parameters():
        param.requires_grad = True

    in_features = model.classifier[1].in_features
    model.classifier[1] = nn.Sequential(
        nn.Dropout(p=0.2),
        nn.Linear(in_features, num_classes)
    )
    return model

def compute_metrics(y_true: List[int], y_pred: List[int], class_names: List[str]) -> Tuple[float, Dict[str, Any], List[List[int]]]:
    num_classes = len(class_names)
    cm = [[0] * num_classes for _ in range(num_classes)]
    for t, p in zip(y_true, y_pred):
        cm[t][p] += 1
    
    report = {}
    for i, name in enumerate(class_names):
        tp = cm[i][i]
        fp = sum(cm[r][i] for r in range(num_classes) if r != i)
        fn = sum(cm[i][c] for c in range(num_classes) if c != i)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
        support = sum(cm[i])
        report[name] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1-score": round(f1, 4),
            "support": support
        }
    
    total = len(y_true)
    acc = sum(cm[i][i] for i in range(num_classes)) / total if total > 0 else 0.0
    macro_prec = sum(report[name]["precision"] for name in class_names) / num_classes
    macro_rec = sum(report[name]["recall"] for name in class_names) / num_classes
    macro_f1 = sum(report[name]["f1-score"] for name in class_names) / num_classes

    report["macro avg"] = {
        "precision": round(macro_prec, 4),
        "recall": round(macro_rec, 4),
        "f1-score": round(macro_f1, 4),
        "support": total
    }
    return acc, report, cm

def run_retraining(
    data_dir: str = "ml/datasets/processed",
    candidate_checkpoint: str = "ml/models/animal_classifier_sanitized_candidate.pth",
    epochs: int = 8,
    batch_size: int = 32,
    lr: float = 0.0007
):
    train_transform, eval_transform = get_transforms()
    base_dataset = ImageFolder(root=data_dir, transform=lambda img: img.convert('RGB'))
    class_names = base_dataset.classes
    num_classes = len(class_names)

    logger.info(f"Target classes ({num_classes}): {class_names}")

    total_size = len(base_dataset)
    test_size = int(total_size * 0.10)
    val_size = int(total_size * 0.10)
    train_size = total_size - val_size - test_size

    train_subset, val_subset, test_subset = random_split(
        base_dataset,
        [train_size, val_size, test_size],
        generator=torch.Generator().manual_seed(SEED)
    )

    logger.info(f"Dataset split: Train={train_size}, Val={val_size}, Test={test_size} (Total={total_size})")

    train_dataset = TransformedSubset(train_subset, transform=train_transform)
    val_dataset = TransformedSubset(val_subset, transform=eval_transform)
    test_dataset = TransformedSubset(test_subset, transform=eval_transform)

    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(test_dataset, batch_size=batch_size, shuffle=False, num_workers=0)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info(f"Training on device: {device}")

    model = build_model(num_classes).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=lr, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    os.makedirs(os.path.dirname(candidate_checkpoint), exist_ok=True)

    best_val_acc = 0.0
    history = []

    logger.info("--- Starting MobileNetV2 Retraining on Sanitized Dataset ---")
    for epoch in range(1, epochs + 1):
        model.train()
        running_train_loss = 0.0
        train_correct = 0
        train_total = 0

        for images, labels in train_loader:
            images, labels = images.to(device), labels.to(device)
            optimizer.zero_grad()
            outputs = model(images)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()

            running_train_loss += loss.item() * images.size(0)
            _, preds = torch.max(outputs, 1)
            train_correct += (preds == labels).sum().item()
            train_total += labels.size(0)

        scheduler.step()

        train_loss = running_train_loss / train_total
        train_acc = train_correct / train_total

        # Validation
        model.eval()
        running_val_loss = 0.0
        val_correct = 0
        val_total = 0

        with torch.no_grad():
            for images, labels in val_loader:
                images, labels = images.to(device), labels.to(device)
                outputs = model(images)
                loss = criterion(outputs, labels)

                running_val_loss += loss.item() * images.size(0)
                _, preds = torch.max(outputs, 1)
                val_correct += (preds == labels).sum().item()
                val_total += labels.size(0)

        val_loss = running_val_loss / val_total
        val_acc = val_correct / val_total

        logger.info(
            f"Epoch [{epoch:02d}/{epochs:02d}] "
            f"Train Loss: {train_loss:.4f}, Train Acc: {train_acc*100:.2f}% | "
            f"Val Loss: {val_loss:.4f}, Val Acc: {val_acc*100:.2f}%"
        )

        history.append({
            "epoch": epoch,
            "train_loss": round(train_loss, 4),
            "train_acc": round(train_acc, 4),
            "val_loss": round(val_loss, 4),
            "val_acc": round(val_acc, 4)
        })

        if val_acc > best_val_acc:
            best_val_acc = val_acc
            torch.save(model.state_dict(), candidate_checkpoint)
            logger.info(f"  --> Saved new best checkpoint to {candidate_checkpoint} (Val Acc: {val_acc*100:.2f}%)")

    # Load best weights for comprehensive test evaluation on genuinely unseen source images
    logger.info(f"Loading best model for test evaluation: {candidate_checkpoint}")
    model.load_state_dict(torch.load(candidate_checkpoint, map_location=device))
    model.eval()

    y_true = []
    y_pred = []
    incorrect_examples = []

    with torch.no_grad():
        for batch_idx, (images, labels) in enumerate(test_loader):
            images, labels = images.to(device), labels.to(device)
            outputs = model(images)
            probs = torch.softmax(outputs, dim=1)
            confs, preds = torch.max(probs, 1)

            for i in range(len(labels)):
                true_label = labels[i].item()
                pred_label = preds[i].item()
                conf = confs[i].item()
                y_true.append(true_label)
                y_pred.append(pred_label)

                if true_label != pred_label:
                    incorrect_examples.append({
                        "true_class": class_names[true_label],
                        "predicted_class": class_names[pred_label],
                        "confidence": round(conf, 4)
                    })

    test_acc, report, conf_mat = compute_metrics(y_true, y_pred, class_names)

    logger.info(f"\n================ CANDIDATE TEST SET EVALUATION ================")
    logger.info(f"Overall Test Accuracy: {test_acc*100:.2f}%\n")
    logger.info(f"{'Class':12s} {'Precision':10s} {'Recall':10s} {'F1-Score':10s} {'Support':8s}")
    for cname in class_names:
        m = report[cname]
        logger.info(f"{cname:12s} {m['precision']:<10.4f} {m['recall']:<10.4f} {m['f1-score']:<10.4f} {m['support']:<8d}")
    logger.info("-" * 52)
    macro = report["macro avg"]
    logger.info(f"{'macro avg':12s} {macro['precision']:<10.4f} {macro['recall']:<10.4f} {macro['f1-score']:<10.4f} {macro['support']:<8d}")

    # Specific investigation of Cow vs Buffalo confusion
    cow_idx = class_names.index("Cow")
    buffalo_idx = class_names.index("Buffalo")
    cow_as_buffalo = conf_mat[cow_idx][buffalo_idx]
    buffalo_as_cow = conf_mat[buffalo_idx][cow_idx]
    logger.info(f"\n--- Specific Investigation: Cow vs Buffalo Confusion ---")
    logger.info(f"Cows misclassified as Buffalo: {cow_as_buffalo}")
    logger.info(f"Buffalos misclassified as Cow: {buffalo_as_cow}")

    # Specific investigation of Rabbit vs Buffalo confusion
    rabbit_idx = class_names.index("Rabbit")
    rabbit_as_buffalo = conf_mat[rabbit_idx][buffalo_idx]
    logger.info(f"Rabbits misclassified as Buffalo: {rabbit_as_buffalo}")

    eval_summary = {
        "candidate_checkpoint": candidate_checkpoint,
        "total_images": total_size,
        "class_names": class_names,
        "splits": {
            "train": train_size,
            "val": val_size,
            "test": test_size
        },
        "test_accuracy": round(test_acc, 4),
        "classification_report": report,
        "confusion_matrix": conf_mat,
        "cow_buffalo_confusion": {
            "cow_as_buffalo": cow_as_buffalo,
            "buffalo_as_cow": buffalo_as_cow
        },
        "rabbit_buffalo_confusion": {
            "rabbit_as_buffalo": rabbit_as_buffalo
        },
        "sample_misclassifications": incorrect_examples[:10],
        "training_history": history
    }

    eval_out = "ml/candidate_evaluation_report.json"
    with open(eval_out, "w") as f:
        json.dump(eval_summary, f, indent=2)
    logger.info(f"Candidate evaluation report saved to {eval_out}")

    return test_acc, class_names

if __name__ == "__main__":
    run_retraining()
