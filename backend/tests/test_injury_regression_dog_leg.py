"""Regression coverage for the dog-leg wound from a full-scene report photo."""

from pathlib import Path

import pytest

from app.ml.injury_detector import animal_injury_detector


WOUND_IMAGE_PATH = Path(__file__).resolve().parents[1] / "uploads/d26a1291b0d44c18858a3df9dde341db.jpg"


def test_default_detector_finds_dog_leg_cut_in_original_photo_coordinates():
    if not WOUND_IMAGE_PATH.is_file():
        pytest.skip("The local dog-leg report photo is unavailable.")

    result = animal_injury_detector.detect(WOUND_IMAGE_PATH.read_bytes())

    assert result["assessment_available"] is True
    assert result["is_injured"] is True
    detection = result["detections"][0]
    assert detection["class_name"] == "cut"
    box = detection["box_normalized"]
    assert 0.5 < box["x1"] < box["x2"] <= 1.0
    assert 0.0 <= box["y1"] < box["y2"] <= 1.0
