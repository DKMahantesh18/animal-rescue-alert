# 🧠 Animal Rescue Alert - Machine Learning Module

This module contains the dataset organization, model training pipeline, evaluation metrics, and export scripts for the animal species and distress severity classifier used in the backend API.

---

## 📁 Directory Layout

```
ml/
├── datasets/
│   ├── raw/           # Unprocessed animal distress images
│   └── processed/     # Resized, normalized & split datasets (train/val/test)
├── notebooks/
│   └── train_classifier.ipynb # Interactive training notebook with visualizations
├── train.py           # CLI script to train Convolutional Neural Network
├── evaluate.py        # CLI script for evaluating model performance
└── requirements.txt   # ML dependencies
```

---

## 🚀 How to Train the Model

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Prepare Dataset**:
   Place raw images into `datasets/raw/` categorized by species folders (`Dog`, `Cat`, `Bird`, `Wildlife`).

3. **Run Training**:
   ```bash
   python train.py --epochs 10 --batch-size 32 --lr 0.001
   ```

4. **Evaluate Model**:
   ```bash
   python evaluate.py --model-path model.pt
   ```

---

## 📊 Model Architecture
- **Base Model**: Transfer Learning with MobileNetV2 / ResNet18 backbone pre-trained on ImageNet.
- **Output Layer**: Multi-head classification for Species (`Dog`, `Cat`, `Bird`, `Wildlife`, `Other`) and Severity (`low`, `medium`, `high`, `critical`).
