"""Compare injury inference settings on original and simulated phone photos."""

import argparse
from collections import defaultdict
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from ultralytics import YOLO


ML_DIR = Path(__file__).resolve().parent
ROOT = ML_DIR.parents[2]
INJURY_DATA = ML_DIR / "data/processed/injury_detection_v9"
ALTERNATE_DATA = ROOT / "ml/datasets/raw"
CLASSES = ("bleeding", "cut", "fracture", "infection")


def scene_id(path):
    return path.name.split(".rf.", 1)[0].casefold()


def labels_for(image):
    return [
        int(line.split()[0])
        for line in (image.parent.parent / "labels" / f"{image.stem}.txt").read_text().splitlines()
        if line.strip()
    ]


def load_samples(split):
    samples = {}
    seen = {
        scene_id(path)
        for folder in ("train", "val", "test")
        for path in (INJURY_DATA / folder / "images").glob("*.jpg")
    }
    for path in sorted((INJURY_DATA / split / "images").glob("*.jpg")):
        labels = set(labels_for(path))
        if labels:
            samples.setdefault(scene_id(path), (path, labels))

    # These independent source datasets label visible injuries as class 4.
    # A negative must have an animal annotation and no injury annotation.
    alternate_split = "valid" if split == "val" else split
    for dataset in ("ds1_injured_animal", "ds3_injured_animal_new"):
        source = ALTERNATE_DATA / dataset
        for folder in {"train", "valid", "test"} - {alternate_split}:
            seen.update(scene_id(path) for path in (source / folder / "images").glob("*.jpg"))
    for dataset in ("ds1_injured_animal", "ds3_injured_animal_new"):
        source = ALTERNATE_DATA / dataset
        for path in sorted((source / alternate_split / "images").glob("*.jpg")):
            label_path = path.parent.parent / "labels" / f"{path.stem}.txt"
            if scene_id(path) in seen or not label_path.is_file():
                continue
            labels = set(labels_for(path))
            if labels.intersection(range(4)) and 4 not in labels:
                samples.setdefault(scene_id(path), (path, set()))
    return list(samples.values())


def photo_variants(path):
    with Image.open(path) as source:
        original = source.convert("RGB")
    dimmed = ImageEnhance.Brightness(original).enhance(0.55)
    compressed = BytesIO()
    original.filter(ImageFilter.GaussianBlur(1.6)).save(compressed, "JPEG", quality=30)
    with Image.open(compressed) as blurred:
        return original, dimmed, blurred.convert("RGB")


def score(outcomes):
    tp, fn, fp, tn = (sum(item[index] for item in outcomes) for index in range(4))
    sensitivity = tp / (tp + fn) if tp + fn else None
    specificity = tn / (tn + fp) if tn + fp else None
    balanced = (sensitivity + specificity) / 2 if specificity is not None and sensitivity is not None else None
    return tp, fn, fp, tn, balanced


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("val", "test"), required=True)
    parser.add_argument("--weights", type=Path, default=ML_DIR / "injury_model/best.pt")
    parser.add_argument("--controls", type=Path, help="Evaluate only the reviewed control photos listed in this file")
    parser.add_argument("--mirror-threshold", type=float, help="Retry with a mirrored photo at this threshold")
    parser.add_argument("--sizes", type=int, nargs="+", default=[384, 512, 640])
    parser.add_argument("--thresholds", type=float, nargs="+", default=[0.10, 0.15, 0.20, 0.25, 0.30, 0.40])
    args = parser.parse_args()
    if args.split == "test" and (len(args.sizes) != len(args.thresholds) or len(args.sizes) > 2):
        parser.error("For test, give only the baseline and the settings selected on validation.")

    model = YOLO(str(args.weights))
    if args.controls:
        paths = args.controls.read_text(encoding="utf-8-sig").splitlines()
        samples = [(Path(path), set()) for path in paths if path.strip()]
    else:
        samples = load_samples(args.split)
    if not samples:
        raise SystemExit("No photos were found.")
    variants = ("original", "dimmed", "blurred/compressed")
    outcomes = defaultdict(list)
    class_hits = defaultdict(int)
    class_totals = defaultdict(int)

    for path, labels in samples:
        for variant, image in zip(variants, photo_variants(path)):
            for class_id in labels:
                class_totals[variant, class_id] += 1
            for size_index, size in enumerate(args.sizes):
                thresholds = args.thresholds if args.split == "val" else [args.thresholds[size_index]]
                prediction_options = {"imgsz": size, "iou": 0.45, "agnostic_nms": False, "device": "cpu", "verbose": False}
                result = model.predict(image, conf=min(thresholds), **prediction_options)[0]
                boxes = list(zip(result.boxes.cls.tolist(), result.boxes.conf.tolist()))
                fallback_labels = None
                for threshold in thresholds:
                    predicted = {int(label) for label, confidence in boxes if confidence >= threshold}
                    if not predicted and args.mirror_threshold is not None:
                        if fallback_labels is None:
                            backup = model.predict(
                                ImageOps.mirror(image), conf=args.mirror_threshold, **prediction_options,
                            )[0]
                            fallback_labels = {int(label) for label in backup.boxes.cls.tolist()}
                        predicted = fallback_labels
                    key = size, threshold, variant
                    outcomes[key].append((
                        bool(labels and predicted), bool(labels and not predicted),
                        bool(predicted and not labels), not (labels or predicted),
                    ))
                    for class_id in labels & predicted:
                        class_hits[key, class_id] += 1

    cohort = "reviewed controls" if args.controls else args.split
    print(f"{cohort}: {len(samples)} source scenes, {sum(not labels for _, labels in samples)} label-negative")
    for key, values in outcomes.items():
        size, threshold, variant = key
        tp, fn, fp, tn, balanced = score(values)
        balanced_display = f"{balanced:.3f}" if balanced is not None else "n/a"
        per_class = "" if args.controls else " ".join(
            f"{name}={class_hits[key, index]}/{class_totals[variant, index]}"
            for index, name in enumerate(CLASSES)
        )
        print(f"{size} @ {threshold:.1%} {variant}: TP={tp} FN={fn} FP={fp} TN={tn} BA={balanced_display} {per_class}")


if __name__ == "__main__":
    main()
