import os
import sys

sys.path.insert(0, 'backend')
from app.ml.classifier import RealAnimalClassifier

clf = RealAnimalClassifier()
print("Production classifier loaded:", clf.is_loaded)
print("Production classes count:", len(clf.class_names))

test_cases = [
    ("backend/uploads/b982e965ea8549c49185c48fa2684496.jpg", "Injured Cow (Report #4)"),
    ("backend/uploads/6bd846880d70403895cda7aeacda3eb1.jpeg", "Buffalo Image"),
    ("backend/uploads/0767ff82aa254c24b0af20ab3e0e0ec6.jpg", "Street Dog"),
    ("backend/uploads/24f22c4adf174281afc7599caa23f1a6.jpg", "Cat")
]

for path, desc in test_cases:
    with open(path, "rb") as f:
        data = f.read()
    res = clf.predict(data)
    print(f"{desc}:")
    print(f"  predicted: {res['animal_type']} (conf: {res['confidence']:.2f}) | is_confident: {res['is_confident']}")
