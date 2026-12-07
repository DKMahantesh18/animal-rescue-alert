"""Train an injury detector on labeled scenes and simulated phone photos."""

import argparse
import random
import shutil
from pathlib import Path

import yaml
from ultralytics import YOLO

from evaluate_injury_inference import CLASSES, load_samples, photo_variants


def build_dataset(destination):
    rng = random.Random(42)
    for split in ("train", "val"):
        images = destination / split / "images"
        labels = destination / split / "labels"
        images.mkdir(parents=True)
        labels.mkdir()
        samples = load_samples(split)
        if not samples or not any(not classes for _, classes in samples):
            raise ValueError(f"{split} requires both injury and label-negative photos")

        for index, (source, classes) in enumerate(samples):
            label_path = source.parent.parent / "labels" / f"{source.stem}.txt"
            annotation = label_path.read_text() if classes else ""
            name = f"scene_{index:04d}"
            shutil.copyfile(source, images / f"{name}.jpg")
            (labels / f"{name}.txt").write_text(annotation)
            if split == "train" and rng.random() < 0.35:
                # Photometric changes preserve the annotated box coordinates.
                variant = rng.choice(photo_variants(source)[1:])
                variant.save(images / f"{name}_phone.jpg", quality=90)
                (labels / f"{name}_phone.txt").write_text(annotation)

    config = destination / "data.yaml"
    with config.open("w") as output:
        yaml.safe_dump({
            "path": destination.as_posix(),
            "train": "train/images",
            "val": "val/images",
            "names": list(CLASSES),
        }, output)
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the experiment")
    parser.add_argument("--weights", default="yolov8s.pt", help="Pretrained model name or checkpoint path")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    config = build_dataset(output / "dataset")
    model = YOLO(args.weights)
    model.train(
        data=str(config), project=str(output), name="run", device=args.device,
        epochs=args.epochs, imgsz=384, batch=16, workers=0, freeze=10,
        optimizer="AdamW", lr0=0.001, seed=42, plots=False,
        hsv_h=0.015, hsv_v=0.25, scale=0.25, mosaic=0.20, close_mosaic=1, patience=20,
    )
    print(f"Candidate weights: {output / 'run/weights/best.pt'}")


if __name__ == "__main__":
    main()
