import os
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def run_yolo_training(
    dataset_yaml: str = "ml/datasets/raw/ds1_injured_animal/data.yaml",
    model_size: str = "yolov8s.pt",
    epochs: int = 10,
    imgsz: int = 640
):
    try:
        from ultralytics import YOLO
        logger.info(f"Initializing YOLO model: {model_size}")
        model = YOLO(model_size)
        logger.info(f"Starting YOLO object-detection training with data: {dataset_yaml}")
        results = model.train(
            data=dataset_yaml, epochs=epochs, imgsz=imgsz, project="ml/models/yolo", hsv_h=0.015, patience=20,
        )
        return results
    except ImportError:
        logger.info(
            "Ultralytics is optional. To run standalone YOLO training:\n"
            "  pip install ultralytics\n"
            "  python ml/yolo_pipeline.py"
        )

if __name__ == "__main__":
    run_yolo_training()
