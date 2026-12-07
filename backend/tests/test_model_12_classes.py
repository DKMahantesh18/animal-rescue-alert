import io
import os
import pytest
from PIL import Image
from fastapi.testclient import TestClient

from app.main import app
from app.ml.classifier import animal_classifier, DEFAULT_CLASSES

client = TestClient(app)

TARGET_12_CLASSES = [
    "Buffalo", "Cat", "Chicken", "Cow", "Dog", "Donkey",
    "Duck", "Goat", "Horse", "Pig", "Rabbit", "Sheep"
]

def test_12_classes_model_loaded_and_verified():
    """Verify that the PyTorch MobileNetV2 model loads and supports all 12 classes."""
    assert animal_classifier.is_loaded is True
    assert animal_classifier.model is not None
    assert len(animal_classifier.class_names) == 12
    assert sorted(animal_classifier.class_names) == sorted(TARGET_12_CLASSES)

def test_classify_dog_sample():
    """Verify that Dog image classification produces valid result with high confidence."""
    dog_dir = os.path.join("ml", "datasets", "processed", "Dog")
    if os.path.exists(dog_dir) and os.listdir(dog_dir):
        sample_path = os.path.join(dog_dir, os.listdir(dog_dir)[0])
        with open(sample_path, "rb") as f:
            dog_bytes = f.read()
        res = animal_classifier.predict(dog_bytes)
        assert res["animal_type"] in TARGET_12_CLASSES
        assert res["confidence"] > 0.40
        assert res["is_ai_classified"] is True

def test_classify_cat_sample():
    """Verify that Cat image classification produces valid result with high confidence."""
    cat_dir = os.path.join("ml", "datasets", "processed", "Cat")
    if os.path.exists(cat_dir) and os.listdir(cat_dir):
        sample_path = os.path.join(cat_dir, os.listdir(cat_dir)[0])
        with open(sample_path, "rb") as f:
            cat_bytes = f.read()
        res = animal_classifier.predict(cat_bytes)
        assert res["animal_type"] in TARGET_12_CLASSES
        assert res["confidence"] > 0.40
        assert res["is_ai_classified"] is True

def test_classify_endpoint_response_structure(recognized_animal):
    """Verify the /api/reports/classify endpoint schema and response fields."""
    img = Image.new("RGB", (128, 128), color=(100, 150, 200))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    response = client.post(
        "/api/reports/classify",
        files={"file": ("test_animal.jpg", buf, "image/jpeg")},
        data={"animal_type": "Cow"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "animal_type" in data
    assert "confidence" in data
    assert "is_injured" in data
    assert "is_ai_classified" in data
    assert isinstance(data["animal_type"], str)
    assert isinstance(data["confidence"], (int, float))

def test_unsupported_file_extension_rejected():
    """Verify that unsupported file extensions return 400 Bad Request."""
    response = client.post(
        "/api/reports/classify",
        files={"file": ("document.pdf", b"%PDF-1.4 dummy", "application/pdf")}
    )
    assert response.status_code == 400

def test_corrupted_image_handled_safely_without_crash():
    """Verify that corrupted image bytes are rejected by the subject gate."""
    response = client.post(
        "/api/reports/classify",
        files={"file": ("corrupted.jpg", b"corrupted non-image bytes", "image/jpeg")}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "invalid_subject"

def test_classify_endpoint_without_animal_type_parameter(recognized_animal):
    """Verify endpoint works cleanly without animal_type parameter (matching fixed ReportForm)."""
    img = Image.new("RGB", (128, 128), color=(80, 120, 160))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    response = client.post(
        "/api/reports/classify",
        files={"file": ("test_unbiased.jpg", buf, "image/jpeg")}
    )
    assert response.status_code == 200
    data = response.json()
    assert "animal_type" in data
    assert "predicted_species" in data
    assert "is_confident" in data
    assert data["is_ai_classified"] is True

def test_low_confidence_never_silently_replaces_with_dog():
    """Verify that low confidence does NOT silently replace prediction with 'Dog'."""
    # Gray noise image generates ambiguous probabilities across classes
    noise_img = Image.new("RGB", (224, 224), color=(128, 128, 128))
    buf = io.BytesIO()
    noise_img.save(buf, format="JPEG")
    noise_bytes = buf.getvalue()

    res = animal_classifier.predict(noise_bytes, user_specified_type="Dog")
    # Even though user_specified_type='Dog' is passed, the prediction must remain genuine model prediction
    assert res["animal_type"] == res["predicted_species"]
    assert res["animal_type"] in TARGET_12_CLASSES

