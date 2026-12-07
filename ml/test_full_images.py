import os
import sys
import glob
import torch
import yaml
from PIL import Image

sys.path.insert(0, 'backend')
from app.ml.classifier import animal_classifier
from app.ml.preprocessing import preprocess_image_bytes

print("=== TESTING PREDICTIONS ON FULL RAW (UNCROPPED) IMAGES ===")
test_dirs = [
    ("ds1_livestock_animals", "ml/datasets/raw/roboflow/ds1_livestock_animals"),
    ("ds3_animals_almfn", "ml/datasets/raw/roboflow/ds3_animals_almfn"),
    ("donkey", "ml/datasets/raw/roboflow/donkey")
]

for tag, base_path in test_dirs:
    yaml_path = os.path.join(base_path, "data.yaml")
    if not os.path.exists(yaml_path):
        continue
    with open(yaml_path) as f:
        y = yaml.safe_load(f)
    names = y.get("names", [])
    
    test_img_dir = os.path.join(base_path, "test", "images")
    test_lbl_dir = os.path.join(base_path, "test", "labels")
    if not os.path.exists(test_img_dir):
        test_img_dir = os.path.join(base_path, "valid", "images")
        test_lbl_dir = os.path.join(base_path, "valid", "labels")

    img_files = glob.glob(os.path.join(test_img_dir, "*.jpg"))[:10]
    print(f"\n--- {tag} ({len(img_files)} sample test images) ---")
    for img_path in img_files:
        base = os.path.splitext(os.path.basename(img_path))[0]
        lbl_path = os.path.join(test_lbl_dir, base + ".txt")
        gt_classes = []
        if os.path.exists(lbl_path):
            with open(lbl_path) as lf:
                for line in lf:
                    p = line.strip().split()
                    if p:
                        idx = int(p[0])
                        if idx < len(names):
                            gt_classes.append(names[idx])
        
        with open(img_path, "rb") as f:
            data = f.read()
        tensor = preprocess_image_bytes(data)
        with torch.no_grad():
            probs = torch.softmax(animal_classifier.model(tensor), dim=1)[0]
        top3 = sorted(zip(animal_classifier.class_names, probs.tolist()), key=lambda x: x[1], reverse=True)[:3]
        top3_str = ", ".join([f"{c}: {p*100:.1f}%" for c, p in top3])
        print(f"  {os.path.basename(img_path)[:35]} | GT: {gt_classes[:2]} | Top-3: {top3_str}")
