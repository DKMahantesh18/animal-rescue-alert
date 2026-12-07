import os
import sys
sys.path.insert(0, 'backend')
from app.ml.classifier import animal_classifier

classes = ['Buffalo', 'Cat', 'Chicken', 'Cow', 'Dog', 'Donkey', 'Duck', 'Goat', 'Horse', 'Pig', 'Rabbit', 'Sheep']
print("Testing inference on 1 image per class across all 12 classes:")
correct = 0
for cls in classes:
    folder = os.path.join('ml', 'datasets', 'processed', cls)
    imgs = os.listdir(folder)
    if imgs:
        sample_path = os.path.join(folder, imgs[0])
        with open(sample_path, 'rb') as f:
            data = f.read()
        res = animal_classifier.predict(data)
        is_match = res['animal_type'] == cls
        if is_match:
            correct += 1
        print(f"  {cls:10s} -> Predicted: {res['animal_type']:10s} (conf: {res['confidence']:.2f}) | Match: {is_match}")

print(f"\nSample single-image validation: {correct}/{len(classes)} correct")
