import os
import json
import logging
from typing import Dict, Any, List, Optional
import torch
import torch.nn as nn
from torchvision import models

from app.ml.preprocessing import preprocess_image_bytes

logger = logging.getLogger(__name__)

# Target 12 domestic animal species classes
DEFAULT_CLASSES = [
    "Buffalo", "Cat", "Chicken", "Cow", "Dog", "Donkey",
    "Duck", "Goat", "Horse", "Pig", "Rabbit", "Sheep"
]

CONFIDENCE_THRESHOLD = 0.40

class RealAnimalClassifier:
    """
    PyTorch MobileNetV2 Image Classifier for 12 Domestic Animal Species.

    Identifies domestic species:
    - Dog, Cat, Cow, Buffalo, Goat, Sheep, Horse, Donkey, Chicken, Pig, Rabbit, Duck.

    NOTE ON SEVERITY & INJURY ASSESSMENT:
    Species classification identifies the animal type and prediction confidence.
    Injury status and severity (Mild, Moderate, Severe, Critical) are clinical/user-reported
    attributes and are NOT derived or claimed by species classification.
    """

    def __init__(self, model_dir: Optional[str] = None, confidence_threshold: float = CONFIDENCE_THRESHOLD):
        self.class_names = DEFAULT_CLASSES
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.is_loaded = False

        # Determine potential model checkpoint locations
        base_dir = os.path.dirname(__file__)
        possible_paths = [
            os.path.join(base_dir, "model", "animal_classifier.pth"),
            os.path.join(base_dir, "models", "animal_classifier.pth"),
            os.path.join("backend", "app", "ml", "model", "animal_classifier.pth"),
            os.path.join("ml", "models", "animal_classifier.pth"),
            os.path.join("..", "ml", "models", "animal_classifier.pth")
        ]
        
        if model_dir:
            possible_paths.insert(0, os.path.join(model_dir, "animal_classifier.pth"))

        self.model_path = None
        for path in possible_paths:
            if os.path.exists(path):
                self.model_path = path
                break

        self._load_model()

    def _load_model(self):
        """
        Loads PyTorch model weights and class names if trained checkpoint exists.
        """
        if not self.model_path or not os.path.exists(self.model_path):
            logger.warning(
                "⚠️ PyTorch model checkpoint 'backend/app/ml/model/animal_classifier.pth' not found. "
                "The backend will operate in fallback mode until model training is executed."
            )
            self.is_loaded = False
            return

        # Attempt to load metadata class names
        class_json_path = os.path.join(os.path.dirname(self.model_path), "class_names.json")
        if os.path.exists(class_json_path):
            try:
                with open(class_json_path, "r") as f:
                    self.class_names = json.load(f)
                logger.info(f"Loaded target class names: {self.class_names}")
            except Exception as e:
                logger.warning(f"Could not parse class_names.json: {e}")

        try:
            device = torch.device("cpu")
            model = models.mobilenet_v2(weights=None)
            in_features = model.classifier[1].in_features

            state_dict = torch.load(self.model_path, map_location=device)

            # Adapt classifier head to match state_dict architecture
            if any(k.startswith("classifier.1.1.") for k in state_dict.keys()):
                model.classifier[1] = nn.Sequential(
                    nn.Dropout(p=0.2),
                    nn.Linear(in_features, len(self.class_names))
                )
            else:
                model.classifier[1] = nn.Linear(in_features, len(self.class_names))

            model.load_state_dict(state_dict)
            model.to(device)
            model.eval()

            self.model = model
            self.is_loaded = True
            logger.info(f"✅ PyTorch MobileNetV2 model successfully loaded from '{self.model_path}' ({len(self.class_names)} classes)")
        except Exception as e:
            logger.error(f"Failed to load PyTorch model from '{self.model_path}': {e}")
            self.is_loaded = False

    def predict(self, image_bytes: bytes, user_specified_type: Optional[str] = None) -> Dict[str, Any]:
        """
        Executes real PyTorch MobileNetV2 inference over image bytes.
        
        Returns dictionary containing predicted species, confidence score,
        confidence flag, and classification metadata.
        """
        if not self.is_loaded or self.model is None:
            # Fallback when model is not yet loaded
            predicted_species = user_specified_type or "Dog"
            return {
                "animal_type": predicted_species,
                "confidence": 0.50,
                "is_confident": False,
                "is_injured": False,
                "severity": "medium",  # User-reported severity (not inferred by ML model)
                "is_ai_classified": False
            }

        try:
            tensor = preprocess_image_bytes(image_bytes)
            with torch.no_grad():
                outputs = self.model(tensor)
                probabilities = torch.softmax(outputs, dim=1)[0]
                confidence, pred_idx = torch.max(probabilities, dim=0)

            raw_confidence = float(confidence.item())
            conf_score = round(raw_confidence, 2)
            predicted_class = self.class_names[pred_idx.item()]

            # Configurable confidence threshold handling:
            # Always return the genuine model prediction and indicate uncertainty without overriding
            is_confident = conf_score >= self.confidence_threshold

            return {
                "animal_type": predicted_class,
                "predicted_species": predicted_class,
                "confidence": conf_score,
                "raw_confidence": raw_confidence,
                "is_confident": is_confident,
                "is_injured": False,
                "severity": "medium",  # Preserved as user/clinical attribute
                "is_ai_classified": True
            }
        except Exception as e:
            logger.error(f"Error during PyTorch ML inference: {e}")
            return {
                "animal_type": user_specified_type or "Dog",
                "confidence": 0.50,
                "is_confident": False,
                "is_injured": False,
                "severity": "medium",
                "is_ai_classified": False
            }

animal_classifier = RealAnimalClassifier()
