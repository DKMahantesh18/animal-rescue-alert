import io
import os
from unittest.mock import patch
import pytest
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient

from app.main import app
from app.ml import subject_gate
from app.ml.injury_detector import animal_injury_detector, severity_from_detections
from app.services.auth_service import get_current_user
from app.services import report_service

client = TestClient(app)

TARGET_INJURY_CLASSES = ["bleeding", "cut", "fracture", "infection"]

def test_injury_detector_loaded_and_valid():
    """Verify that the YOLOv8n injury detector checkpoint is loaded with 4 injury classes."""
    assert animal_injury_detector.is_loaded is True
    assert animal_injury_detector.model is not None
    classes_list = list(animal_injury_detector.class_names.values())
    for expected in TARGET_INJURY_CLASSES:
        assert expected in classes_list

def test_negative_control_image_no_false_positive():
    """Verify that a clean synthetic control image returns is_injured=False and 0 detections."""
    clean_img = Image.new("RGB", (300, 300), color=(200, 220, 240))
    draw = ImageDraw.Draw(clean_img)
    draw.rectangle([50, 50, 250, 250], fill=(230, 230, 230))
    buf = io.BytesIO()
    clean_img.save(buf, format="JPEG")
    buf.seek(0)

    res = animal_injury_detector.detect(buf.getvalue(), conf_threshold=0.20)
    assert res["is_injured"] is False
    assert res["detections_count"] == 0
    assert len(res["detections"]) == 0
    assert res["confidence_threshold"] == 0.20
    assert "No visible injury detected" in res["message"]

def test_classify_endpoint_dual_model_integration(recognized_animal):
    """Verify that /api/reports/classify returns both species classification and injury detection."""
    clean_img = Image.new("RGB", (256, 256), color=(140, 160, 180))
    buf = io.BytesIO()
    clean_img.save(buf, format="JPEG")
    buf.seek(0)

    response = client.post(
        "/api/reports/classify",
        files={"file": ("control_sample.jpg", buf, "image/jpeg")}
    )
    assert response.status_code == 200
    data = response.json()

    # Species classifier assertions
    assert "animal_type" in data
    assert "predicted_species" in data
    assert "species_confidence" in data
    assert "species_model" in data
    assert data["species_model"] == "PyTorch MobileNetV2 (12 Classes)"

    # Injury detector assertions
    assert "is_injured" in data
    assert "injury_detected" in data
    assert "injury_count" in data
    assert "injury_confidence_threshold" in data
    assert "injury_detections" in data
    assert "injury_model" in data
    assert data["injury_model"] == "YOLOv8n Animal Injury Detector"
    assert data["injury_assessment_available"] is True
    assert data["injury_confidence_threshold"] == 0.15
    assert isinstance(data["injury_detections"], list)


def test_class_aware_injury_nms_applies_to_original_and_mirror(monkeypatch):
    buf = io.BytesIO()
    Image.new("RGB", (32, 32)).save(buf, format="PNG")
    monkeypatch.setattr(animal_injury_detector, "mirror_conf", animal_injury_detector.default_conf)

    with patch.object(animal_injury_detector.model, "predict") as predict:
        predict.return_value[0].boxes = []
        assessment = animal_injury_detector.detect(buf.getvalue())

    assert assessment["assessment_available"] is True
    assert predict.call_count == 2
    for call in predict.call_args_list:
        assert call.kwargs["conf"] == 0.15
        assert call.kwargs["iou"] == 0.45
        assert call.kwargs["agnostic_nms"] is False

@pytest.mark.parametrize(("species", "raw_confidence", "is_classified", "person_detected"), [
    ("Dog", 0.749, True, False),
    ("Human", 0.99, True, False),
    ("Unknown", 0.99, True, False),
    ("Dog", 0.99, False, False),
    ("Dog", 0.99, True, True),
])
def test_invalid_subject_stops_before_injury_detection(species, raw_confidence, is_classified, person_detected):
    prediction = {
        "animal_type": species,
        "predicted_species": species,
        "confidence": round(raw_confidence, 2),
        "raw_confidence": raw_confidence,
        "is_ai_classified": is_classified,
    }
    with (
        patch.object(subject_gate.animal_classifier, "predict", return_value=prediction),
        patch.object(subject_gate, "has_person", return_value=person_detected) as person_check,
        patch.object(animal_injury_detector, "detect") as detect_injury,
    ):
        response = client.post(
            "/api/reports/classify",
            files={"file": ("test.jpg", b"test photo bytes", "image/jpeg")},
            data={"animal_type": "Dog"},
        )
        detect_injury.assert_not_called()
        if person_detected:
            person_check.assert_called_once()
        else:
            person_check.assert_not_called()
    assert response.status_code == 200
    assert response.json() == {
        "status": "invalid_subject",
        "message": "No animal detected. Please upload a clear photo of an animal.",
    }


def test_invalid_subject_stops_report_submission_before_saving(recognized_animal):
    with (
        patch.dict(app.dependency_overrides, {get_current_user: lambda: object()}),
        patch.object(subject_gate, "has_person", return_value=True),
        patch.object(animal_injury_detector, "detect") as detect_injury,
        patch.object(report_service, "save_uploaded_file") as save_photo,
    ):
        response = client.post(
            "/api/reports",
            files={"file": ("test.jpg", b"test photo bytes", "image/jpeg")},
            data={"title": "Test", "description": "Test report", "latitude": "1", "longitude": "1"},
        )
    assert response.status_code == 422
    assert response.json() == subject_gate.INVALID_SUBJECT_RESPONSE
    detect_injury.assert_not_called()
    save_photo.assert_not_called()

def test_low_confidence_injury_does_not_raise_dispatch_severity():
    detections = [{"class_name": "bleeding", "confidence": 0.12}]
    assert severity_from_detections(detections) == "medium"
    assert severity_from_detections([{"class_name": "cut", "confidence": 0.20}]) == "high"
    assert severity_from_detections([{"class_name": "bleeding", "confidence": 0.20}]) == "critical"

def test_positive_test_set_image_detection():
    """Verify that positive test set injury image detects injuries with valid bounding boxes."""
    test_dir = os.path.join("app", "ml", "data", "processed", "injury_detection_v9", "test", "images")
    if not os.path.exists(test_dir):
        test_dir = os.path.join("backend", "app", "ml", "data", "processed", "injury_detection_v9", "test", "images")

    if os.path.exists(test_dir):
        # Find sample that has detections
        test_files = [f for f in os.listdir(test_dir) if f.startswith("bleeding14_jpg")]
        if test_files:
            sample_path = os.path.join(test_dir, test_files[0])
            with open(sample_path, "rb") as f:
                img_bytes = f.read()

            res = animal_injury_detector.detect(img_bytes, conf_threshold=0.20)
            assert res["is_injured"] is True
            assert res["detections_count"] >= 1
            for d in res["detections"]:
                assert d["class_name"] in TARGET_INJURY_CLASSES
                assert 0.0 <= d["confidence"] <= 1.0
                # Normalized coordinates between 0 and 1
                norm = d["box_normalized"]
                assert 0.0 <= norm["x1"] <= 1.0
                assert 0.0 <= norm["y1"] <= 1.0
                assert 0.0 <= norm["x2"] <= 1.0
                assert 0.0 <= norm["y2"] <= 1.0
                assert norm["width"] > 0
                assert norm["height"] > 0
