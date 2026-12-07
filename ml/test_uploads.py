import os
import sys
import glob
import torch

sys.path.insert(0, 'backend')
from app.ml.classifier import animal_classifier
from app.ml.preprocessing import preprocess_image_bytes

print("=== TESTING ALL IMAGES IN backend/uploads/ ===")
for fpath in glob.glob("backend/uploads/*.jp*g"):
    with open(fpath, "rb") as f:
        data = f.read()
    res = animal_classifier.predict(data, user_specified_type="Dog")
    tensor = preprocess_image_bytes(data)
    with torch.no_grad():
        probs = torch.softmax(animal_classifier.model(tensor), dim=1)[0]
    top3 = sorted(zip(animal_classifier.class_names, probs.tolist()), key=lambda x: x[1], reverse=True)[:3]
    top3_str = ", ".join([f"{c}: {p*100:.1f}%" for c, p in top3])
    print(f"{os.path.basename(fpath)}:")
    print(f"  predicted: {res['animal_type']} (conf: {res['confidence']}) | top-3: {top3_str}")
