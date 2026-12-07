import os
import io
import json
import logging
from typing import Dict, Any, List, Optional
from PIL import Image, ImageOps

logger = logging.getLogger("animal_rescue.injury_detector")

DEFAULT_INJURY_CLASSES = {0: "bleeding", 1: "cut", 2: "fracture", 3: "infection"}
DEFAULT_INJURY_CONFIDENCE = 0.15
INJURY_NMS_IOU = 0.45
SEVERITY_CONFIDENCE = 0.15


def severity_from_detections(detections: List[Dict[str, Any]]) -> str:
    severity = "medium"
    for detection in detections:
        if detection["confidence"] < SEVERITY_CONFIDENCE:
            continue
        if detection["class_name"] in {"bleeding", "fracture"}:
            return "critical"
        severity = "high"
    return severity


class AnimalInjuryDetector:
    """
    Dedicated object-detection inference service using the trained YOLOv8n checkpoint.
    Detects and localizes visible animal injuries (bleeding, cut, fracture, infection)
    with bounding boxes and confidence scores.
    
    Isolated from the 12-class animal species classifier (animal_classifier.pth).
    """

    def __init__(
        self,
        model_path: str = "backend/app/ml/injury_model/best.pt",
        classes_path: str = "backend/app/ml/injury_model/injury_classes.json",
        default_conf: float = DEFAULT_INJURY_CONFIDENCE,
        mirror_conf: Optional[float] = None,
    ):
        self.model_path = model_path
        self.classes_path = classes_path
        self.default_conf = default_conf
        self.mirror_conf = mirror_conf
        self.model = None
        self.class_names = DEFAULT_INJURY_CLASSES.copy()
        self.is_loaded = False

        self._load_class_names()
        self._load_model()

    def _resolve_path(self, path: str) -> str:
        if os.path.isabs(path) and os.path.exists(path):
            return path
        candidates = [
            path,
            os.path.join(os.getcwd(), path),
            os.path.join(os.path.dirname(__file__), "injury_model", os.path.basename(path)),
            os.path.join(os.path.dirname(__file__), "..", "..", path),
            os.path.join(os.path.dirname(__file__), "..", "..", "backend", path)
        ]
        for c in candidates:
            if os.path.exists(c):
                return os.path.abspath(c)
        return path

    def _load_class_names(self):
        resolved = self._resolve_path(self.classes_path)
        if os.path.exists(resolved):
            try:
                with open(resolved, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        if "id_to_name" in data and isinstance(data["id_to_name"], dict):
                            self.class_names = {int(k): str(v) for k, v in data["id_to_name"].items()}
                        elif "classes" in data and isinstance(data["classes"], list):
                            self.class_names = {i: str(v) for i, v in enumerate(data["classes"])}
                        else:
                            self.class_names = {int(k): str(v) for k, v in data.items() if str(k).isdigit()}
                    elif isinstance(data, list):
                        self.class_names = {i: str(v) for i, v in enumerate(data)}
                logger.info(f"Loaded {len(self.class_names)} injury classes from {resolved}")
            except Exception as e:
                logger.warning(f"Failed to load injury classes JSON ({e}), using default 4 classes.")

    def _load_model(self):
        resolved_path = self._resolve_path(self.model_path)
        if not os.path.exists(resolved_path):
            logger.warning(f"YOLOv8n injury checkpoint not found at '{resolved_path}'. Detector disabled.")
            self.is_loaded = False
            return

        try:
            from ultralytics import YOLO
            self.model = YOLO(resolved_path)
            # If model has names attribute, synchronize
            if hasattr(self.model, "names") and isinstance(self.model.names, dict):
                self.class_names = {int(k): str(v) for k, v in self.model.names.items()}
            self.is_loaded = True
            logger.info(f"✅ YOLOv8n Animal Injury Detector loaded successfully from '{resolved_path}'")
        except Exception as e:
            logger.error(f"Failed to load YOLOv8n injury detector from '{resolved_path}': {e}")
            self.is_loaded = False

    def detect(self, image_bytes: bytes, conf_threshold: Optional[float] = None) -> Dict[str, Any]:
        """
        Executes YOLOv8n object detection on image bytes.
        
        Returns:
            Dict containing:
            - is_injured (bool): True if at least one injury box detected
            - detections_count (int): Number of detected bounding boxes
            - confidence_threshold (float): Threshold for the original photo
            - detections (list): List of dicts with {class_name, confidence, box_xyxy, box_normalized}
            - image_dimensions (dict): {width, height}
            - model_name (str): Model identifier
        """
        conf = conf_threshold if conf_threshold is not None else self.default_conf

        if not self.is_loaded or self.model is None:
            return {
                "assessment_available": False,
                "is_injured": False,
                "detections_count": 0,
                "confidence_threshold": conf,
                "detections": [],
                "image_dimensions": {"width": 0, "height": 0},
                "model_name": "YOLOv8n Injury Detector (Unavailable)",
                "message": "Injury detector model weights not loaded."
            }

        try:
            pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            orig_w, orig_h = pil_img.size

            prediction_options = {"iou": INJURY_NMS_IOU, "agnostic_nms": False, "imgsz": 384, "verbose": False}
            boxes = self.model.predict(source=pil_img, conf=conf, **prediction_options)[0].boxes
            mirrored = self.mirror_conf is not None and conf_threshold is None and not len(boxes)
            if mirrored:
                boxes = self.model.predict(
                    source=ImageOps.mirror(pil_img), conf=self.mirror_conf, **prediction_options,
                )[0].boxes

            detections: List[Dict[str, Any]] = []
            for box in boxes:
                xmin, ymin, xmax, ymax = box.xyxy[0].tolist()
                if mirrored:
                    xmin, xmax = orig_w - xmax, orig_w - xmin
                box_conf = float(box.conf[0].item())
                cls_id = int(box.cls[0].item())
                cls_name = self.class_names.get(cls_id, f"injury_{cls_id}")

                norm_x1 = max(0.0, min(1.0, round(xmin / orig_w, 4)))
                norm_y1 = max(0.0, min(1.0, round(ymin / orig_h, 4)))
                norm_x2 = max(0.0, min(1.0, round(xmax / orig_w, 4)))
                norm_y2 = max(0.0, min(1.0, round(ymax / orig_h, 4)))

                detections.append({
                    "class_name": cls_name,
                    "confidence": box_conf,
                    "confidence_pct": round(box_conf * 100, 1),
                    "box_xyxy": [round(xmin, 1), round(ymin, 1), round(xmax, 1), round(ymax, 1)],
                    "box_normalized": {
                        "x1": norm_x1,
                        "y1": norm_y1,
                        "x2": norm_x2,
                        "y2": norm_y2,
                        "width": round(norm_x2 - norm_x1, 4),
                        "height": round(norm_y2 - norm_y1, 4)
                    }
                })

            is_injured = len(detections) > 0
            message = (
                f"Detected {len(detections)} visible injury area(s)."
                if is_injured
                else f"No visible injury detected above the {conf:.1%} confidence threshold."
            )

            return {
                "assessment_available": True,
                "is_injured": is_injured,
                "detections_count": len(detections),
                "confidence_threshold": conf,
                "detections": detections,
                "image_dimensions": {"width": orig_w, "height": orig_h},
                "model_name": "YOLOv8n Animal Injury Detector",
                "message": message
            }

        except Exception as e:
            logger.error(f"Error during YOLOv8n injury detection: {e}", exc_info=True)
            return {
                "assessment_available": False,
                "is_injured": False,
                "detections_count": 0,
                "confidence_threshold": conf,
                "detections": [],
                "image_dimensions": {"width": 0, "height": 0},
                "model_name": "YOLOv8n Animal Injury Detector",
                "error": str(e),
                "message": "Injury assessment could not process this photo."
            }

def load_default_detector() -> AnimalInjuryDetector:
    checkpoint = os.path.join(os.path.dirname(__file__), "injury_model", "phone_augmented.pt")
    if os.path.isfile(checkpoint):
        detector = AnimalInjuryDetector(model_path=checkpoint, mirror_conf=DEFAULT_INJURY_CONFIDENCE)
        if detector.is_loaded:
            return detector
    return AnimalInjuryDetector()


animal_injury_detector = load_default_detector()
