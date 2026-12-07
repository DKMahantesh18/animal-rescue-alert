import io
import logging
from pathlib import Path

from PIL import Image

from app.ml.classifier import DEFAULT_CLASSES, animal_classifier

logger = logging.getLogger(__name__)

MIN_SPECIES_CONFIDENCE = 0.75
INVALID_SUBJECT_RESPONSE = {
    "status": "invalid_subject",
    "message": "No animal detected. Please upload a clear photo of an animal.",
}


class InvalidSubjectError(Exception):
    pass


def load_person_detector():
    module_dir = Path(__file__).resolve().parent
    checkpoints = (module_dir / "model" / "yolov8n.pt", module_dir.parents[2] / "yolov8n.pt")
    checkpoint = next((path for path in checkpoints if path.is_file()), None)
    if checkpoint is None:
        logger.warning("Person detector checkpoint is unavailable; using the species confidence gate.")
        return None, None

    try:
        from ultralytics import YOLO

        model = YOLO(str(checkpoint))
        person_class = next((class_id for class_id, name in model.names.items() if name == "person"), None)
        if person_class is not None:
            return model, person_class
        logger.warning("Person detector checkpoint has no person class.")
    except Exception:
        logger.exception("Could not load the person detector checkpoint.")
    return None, None


person_detector, person_class = load_person_detector()


def has_person(image_bytes: bytes) -> bool:
    if person_detector is None:
        return False

    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            result = person_detector.predict(
                source=image.convert("RGB"), classes=[person_class], conf=0.50, imgsz=640, device="cpu", verbose=False,
            )[0]
        return len(result.boxes) > 0
    except Exception:
        logger.exception("Could not check the photo for people.")
        return False


def classify_animal_subject(image_bytes: bytes, user_specified_type: str | None = None):
    species = animal_classifier.predict(image_bytes, user_specified_type=user_specified_type)
    confidence = species.get("raw_confidence", species.get("confidence", 0.0))
    if (
        species.get("is_ai_classified")
        and species.get("predicted_species") in DEFAULT_CLASSES
        and confidence >= MIN_SPECIES_CONFIDENCE
        and not has_person(image_bytes)
    ):
        return species
    raise InvalidSubjectError
