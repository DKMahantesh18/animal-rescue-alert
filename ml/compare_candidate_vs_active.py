"""
Comparison script: Candidate Sanitized Model vs Active Production Model.
Evaluates:
1. Real upload images in backend/uploads/ (including the injured cow and buffalo).
2. Sample unseen images across all 12 classes.
"""

import os
import sys
import torch
from PIL import Image

sys.path.insert(0, 'backend')
from app.ml.classifier import animal_classifier, RealAnimalClassifier
from app.ml.preprocessing import preprocess_image_bytes

classes = ['Buffalo', 'Cat', 'Chicken', 'Cow', 'Dog', 'Donkey', 'Duck', 'Goat', 'Horse', 'Pig', 'Rabbit', 'Sheep']

candidate_path = "ml/models/animal_classifier_sanitized_candidate.pth"
active_path = "backend/app/ml/model/animal_classifier.pth"

# Load candidate model
candidate_classifier = RealAnimalClassifier()
candidate_state = torch.load(candidate_path, map_location="cpu")
candidate_classifier.model.load_state_dict(candidate_state)
candidate_classifier.model.eval()

print("==================================================================")
print("1. EVALUATION ON REAL USER UPLOADED IMAGES")
print("==================================================================")
test_uploads = [
    ("backend/uploads/b982e965ea8549c49185c48fa2684496.jpg", "Injured Cow (Report #4)"),
    ("backend/uploads/6bd846880d70403895cda7aeacda3eb1.jpeg", "Buffalo Report Image"),
    ("backend/uploads/0767ff82aa254c24b0af20ab3e0e0ec6.jpg", "Street Dog Report Image"),
    ("backend/uploads/24f22c4adf174281afc7599caa23f1a6.jpg", "Cat Report Image")
]

for fpath, label in test_uploads:
    if not os.path.exists(fpath):
        continue
    with open(fpath, "rb") as f:
        img_bytes = f.read()

    # Active model prediction
    res_active = animal_classifier.predict(img_bytes)
    # Candidate model prediction
    res_candidate = candidate_classifier.predict(img_bytes)

    tensor = preprocess_image_bytes(img_bytes)
    with torch.no_grad():
        cand_probs = torch.softmax(candidate_classifier.model(tensor), dim=1)[0]
    cand_top3 = sorted(zip(classes, cand_probs.tolist()), key=lambda x: x[1], reverse=True)[:3]
    cand_top3_str = ", ".join([f"{c}: {p*100:.1f}%" for c, p in cand_top3])

    print(f"File: {os.path.basename(fpath)} [{label}]")
    print(f"  OLD Model : {res_active['animal_type']} (conf: {res_active['confidence']:.2f})")
    print(f"  CANDIDATE : {res_candidate['animal_type']} (conf: {res_candidate['confidence']:.2f}) | Top-3: {cand_top3_str}")
    print()

print("==================================================================")
print("2. CANDIDATE ACCURACY ON 1 SAMPLE PER CLASS (ALL 12 CLASSES)")
print("==================================================================")
correct = 0
for cls in classes:
    cdir = os.path.join("ml", "datasets", "processed", cls)
    if os.path.exists(cdir) and os.listdir(cdir):
        sample_path = os.path.join(cdir, os.listdir(cdir)[0])
        with open(sample_path, "rb") as f:
            data = f.read()
        res = candidate_classifier.predict(data)
        is_match = res["animal_type"] == cls
        if is_match:
            correct += 1
        print(f"  {cls:10s} -> Predicted: {res['animal_type']:10s} (conf: {res['confidence']:.2f}) | Match: {is_match}")

print(f"\nCandidate Score across sample images: {correct}/{len(classes)} correct")
