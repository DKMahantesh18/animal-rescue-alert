"""
Diagnostic Audit Script for Animal Rescue Alert Model & Inference Pipeline.
Audits:
1. Model checkpoint, architecture, output layer, class mapping.
2. Preprocessing comparison across train/val/inference/API.
3. Top-3 class probabilities and predictions on test images.
4. Dataset contamination (Buffalo images in Cow, crop duplication).
5. Confidence threshold fallback behavior with user_specified_type="Dog".
"""

import os
import sys
import json
import glob
import torch
import torch.nn as nn
from PIL import Image
import requests

sys.path.insert(0, 'backend')
from app.ml.classifier import animal_classifier, RealAnimalClassifier
from app.ml.preprocessing import preprocess_image_bytes

print("==================================================================")
print("1. MODEL CHECKPOINT & ARCHITECTURE AUDIT")
print("==================================================================")
ckpt_path = "backend/app/ml/model/animal_classifier.pth"
json_path = "backend/app/ml/model/class_names.json"

print(f"Checkpoint path: {ckpt_path}")
print(f"Checkpoint exists: {os.path.exists(ckpt_path)}, size: {os.path.getsize(ckpt_path)} bytes")

with open(json_path) as f:
    class_names = json.load(f)
print(f"Class names ({len(class_names)}): {class_names}")

sd = torch.load(ckpt_path, map_location="cpu")
print("Classifier weights in checkpoint:")
for k in sd:
    if "classifier" in k:
        print(f"  {k}: shape {sd[k].shape}")

print(f"\nLive classifier instance in backend:")
print(f"  is_loaded: {animal_classifier.is_loaded}")
print(f"  model_path: {animal_classifier.model_path}")
print(f"  class_names: {animal_classifier.class_names}")
print(f"  confidence_threshold: {animal_classifier.confidence_threshold}")

print("\n==================================================================")
print("2. DATASET CONTAMINATION & CROPPING AUDIT")
print("==================================================================")
# Check for Buffalo in Cow
cow_dir = "ml/datasets/processed/Cow"
cow_files = os.listdir(cow_dir) if os.path.exists(cow_dir) else []
buffalo_in_cow = [f for f in cow_files if "buffalo" in f.lower()]
print(f"Total files in processed/Cow: {len(cow_files)}")
print(f"Files in processed/Cow with 'buffalo' in filename: {len(buffalo_in_cow)}")
for f in buffalo_in_cow[:5]:
    print(f"  -> Contaminated file: {f}")

# Check source image diversity in processed/Buffalo
buffalo_dir = "ml/datasets/processed/Buffalo"
buffalo_files = os.listdir(buffalo_dir) if os.path.exists(buffalo_dir) else []
# Extract source base name before '_crop'
source_bases = set()
for f in buffalo_files:
    if "_crop" in f:
        source_bases.add(f.split("_crop")[0])
    else:
        source_bases.add(f)
print(f"\nTotal files in processed/Buffalo: {len(buffalo_files)}")
print(f"Unique source images in processed/Buffalo: {len(source_bases)}")
print(f"Average crops per source image in Buffalo: {len(buffalo_files) / max(1, len(source_bases)):.1f}")

# Check source diversity for all classes
print("\nUnique source image count per class in processed/:")
for c in class_names:
    cdir = os.path.join("ml", "datasets", "processed", c)
    if os.path.exists(cdir):
        cfiles = os.listdir(cdir)
        sbases = set(f.split("_crop")[0] if "_crop" in f else f for f in cfiles)
        print(f"  {c:10s}: {len(cfiles):4d} total crops from {len(sbases):3d} unique source images")

print("\n==================================================================")
print("3. LIVE REPRODUCTION OF PREDICTIONS ACROSS ALL 12 CLASSES")
print("==================================================================")
api_url = "http://127.0.0.1:8000/api/reports/classify"

results = []
for cname in class_names:
    cdir = os.path.join("ml", "datasets", "processed", cname)
    if not os.path.exists(cdir) or not os.listdir(cdir):
        continue
    sample_file = os.path.join(cdir, os.listdir(cdir)[0])
    with open(sample_file, "rb") as f:
        img_bytes = f.read()

    # Direct checkpoint prediction
    tensor = preprocess_image_bytes(img_bytes)
    with torch.no_grad():
        outputs = animal_classifier.model(tensor)
        probs = torch.softmax(outputs, dim=1)[0]
    
    top3_indices = torch.topk(probs, 3).indices.tolist()
    top3 = [(class_names[idx], round(probs[idx].item(), 4)) for idx in top3_indices]

    # Predict with animal_type='Dog' (frontend default)
    pred_with_dog = animal_classifier.predict(img_bytes, user_specified_type="Dog")

    # Live API prediction
    api_res = None
    try:
        r = requests.post(
            api_url,
            files={"file": (os.path.basename(sample_file), img_bytes, "image/jpeg")},
            data={"animal_type": "Dog"},
            timeout=3
        )
        if r.status_code == 200:
            api_res = r.json()
    except Exception as e:
        api_res = f"API Error: {e}"

    results.append({
        "ground_truth": cname,
        "sample_file": os.path.basename(sample_file),
        "top3_classes": top3,
        "direct_predicted_class": top3[0][0],
        "direct_confidence": top3[0][1],
        "classifier_returned_animal_type": pred_with_dog.get("animal_type"),
        "is_confident": pred_with_dog.get("is_confident"),
        "api_returned_animal_type": api_res.get("animal_type") if isinstance(api_res, dict) else api_res,
        "api_confidence": api_res.get("confidence") if isinstance(api_res, dict) else None
    })

print(f"{'Ground Truth':12s} | {'Top-1 Predicted':12s} {'Conf':6s} | {'Top-2 Predicted':12s} {'Conf':6s} | {'API Result (w/ Dog default)':25s}")
print("-" * 80)
for r in results:
    t1 = f"{r['top3_classes'][0][0]} ({r['top3_classes'][0][1]:.2f})"
    t2 = f"{r['top3_classes'][1][0]} ({r['top3_classes'][1][1]:.2f})"
    api_display = f"{r['api_returned_animal_type']} (conf: {r['api_confidence']})"
    print(f"{r['ground_truth']:12s} | {t1:18s} | {t2:18s} | {api_display}")

print("\n==================================================================")
print("4. CONFIDENCE FALLBACK & FRONTEND BUG ANALYSIS")
print("==================================================================")
print("Testing prediction on an ambiguous/low-confidence image:")
# Create an ambiguous image with gray noise
noise_img = Image.new("RGB", (224, 224), color=(128, 128, 128))
import io
buf = io.BytesIO()
noise_img.save(buf, format="JPEG")
noise_bytes = buf.getvalue()

tensor = preprocess_image_bytes(noise_bytes)
with torch.no_grad():
    probs = torch.softmax(animal_classifier.model(tensor), dim=1)[0]
top1_conf = probs.max().item()
top1_cls = class_names[probs.argmax().item()]
print(f"  Raw model output on noise image: {top1_cls} with confidence {top1_conf:.2f}")

pred_fallback = animal_classifier.predict(noise_bytes, user_specified_type="Dog")
print(f"  predict(user_specified_type='Dog') returns:")
print(f"    animal_type: {pred_fallback['animal_type']}")
print(f"    predicted_species: {pred_fallback.get('predicted_species')}")
print(f"    confidence: {pred_fallback['confidence']}")
print(f"    is_confident: {pred_fallback['is_confident']}")

print("\nDIAGNOSIS COMPLETE.")
