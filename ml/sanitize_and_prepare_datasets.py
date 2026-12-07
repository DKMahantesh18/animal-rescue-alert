"""
Dataset Sanitization and 1-Crop-Per-Source Extraction Script.
Fixes:
1. Purges the 37 contaminated buffalo images from the Cow class.
2. Enforces strictly ONE crop per unique source image to eliminate data leakage.
3. Adds 10% context padding around bounding boxes to improve real-world generalization.
4. Uses MD5 deduplication across all sources.
5. Produces a detailed sanitization_manifest.json.
"""

import os
import glob
import hashlib
import json
import logging
import yaml
from PIL import Image
from collections import defaultdict

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

TARGET_CLASSES = [
    "Buffalo", "Cat", "Chicken", "Cow", "Dog", "Donkey",
    "Duck", "Goat", "Horse", "Pig", "Rabbit", "Sheep"
]

TARGET_MAP = {
    "ds1": {
        "bull": "Cow",
        "cattle": "Cow",
        "chicken": "Chicken",
        "duck": "Duck",
        "goat": "Goat",
        "horse": "Horse",
        "pig": "Pig",
        "rabbit": "Rabbit",
        "sheep": "Sheep"
    },
    "ds3": {
        "buffalo": "Buffalo",
        "chicken": "Chicken",
        "cow": "Cow",
        "goat": "Goat",
        "pig": "Pig",
        "sheep": "Sheep",
        "cat": "Cat",
        "dog": "Dog",
        "horse": "Horse"
    },
    "donkey": {
        "donkey": "Donkey"
    }
}

TARGET_PER_CLASS = 150  # Balanced target of unique source images per class
MIN_CROP_DIM = 40

def get_image_hash(img: Image.Image) -> str:
    thumb = img.resize((32, 32)).convert("L")
    return hashlib.md5(thumb.tobytes()).hexdigest()

def sanitize_and_prepare(
    processed_dir: str = "ml/datasets/processed"
):
    logger.info("--- Starting Dataset Sanitization Pipeline ---")
    manifest = {
        "removed_contaminated_files": [],
        "retained_existing_counts": {},
        "unique_source_counts": {},
        "total_images_per_class": {}
    }

    # 1. Purge contaminated buffalo images from processed/Cow
    cow_dir = os.path.join(processed_dir, "Cow")
    if os.path.exists(cow_dir):
        for fname in list(os.listdir(cow_dir)):
            if "buffalo" in fname.lower():
                fpath = os.path.join(cow_dir, fname)
                manifest["removed_contaminated_files"].append(fname)
                try:
                    os.remove(fpath)
                except Exception as e:
                    logger.warning(f"Could not remove {fpath}: {e}")
        logger.info(f"Removed {len(manifest['removed_contaminated_files'])} contaminated buffalo images from Cow class.")

    # 2. Reset other synthetic crop folders while preserving verified Cat, Dog, and genuine Cow
    seen_hashes = set()
    source_counts = defaultdict(int)

    # Re-scan verified genuine images in Cow, Dog, Cat
    for cls in ["Cat", "Dog", "Cow"]:
        cdir = os.path.join(processed_dir, cls)
        if os.path.exists(cdir):
            for fname in os.listdir(cdir):
                # If it's not a multi-crop from previous run
                if "_crop" in fname:
                    continue  # We will regenerate clean 1-crop-per-source images
                fpath = os.path.join(cdir, fname)
                if os.path.isfile(fpath) and fname.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                    try:
                        with Image.open(fpath) as img:
                            rgb = img.convert("RGB")
                            h = get_image_hash(rgb)
                            if h not in seen_hashes:
                                seen_hashes.add(h)
                                source_counts[cls] += 1
                    except Exception as e:
                        pass

    # Clean out any previous '_crop' files from all classes to prevent duplicate crops of same source
    for cls in TARGET_CLASSES:
        cdir = os.path.join(processed_dir, cls)
        if os.path.exists(cdir):
            for fname in list(os.listdir(cdir)):
                if "_crop" in fname:
                    try:
                        os.remove(os.path.join(cdir, fname))
                    except Exception:
                        pass

    logger.info(f"Preserved genuine baseline images: Cat={source_counts['Cat']}, Dog={source_counts['Dog']}, Cow={source_counts['Cow']}")
    manifest["retained_existing_counts"] = dict(source_counts)

    # 3. Extract exactly ONE padded crop per UNIQUE source image from raw datasets
    yolo_sources = [
        {
            "tag": "ds1",
            "path": os.path.join("ml", "datasets", "raw", "roboflow", "ds1_livestock_animals"),
            "mapping": TARGET_MAP["ds1"]
        },
        {
            "tag": "ds3",
            "path": os.path.join("ml", "datasets", "raw", "roboflow", "ds3_animals_almfn"),
            "mapping": TARGET_MAP["ds3"]
        },
        {
            "tag": "donkey",
            "path": os.path.join("ml", "datasets", "raw", "roboflow", "donkey"),
            "mapping": TARGET_MAP["donkey"]
        }
    ]

    for source in yolo_sources:
        tag = source["tag"]
        src_path = source["path"]
        class_map = source["mapping"]

        if not os.path.exists(src_path):
            continue

        yaml_path = os.path.join(src_path, "data.yaml")
        if not os.path.exists(yaml_path):
            continue

        with open(yaml_path, "r") as f:
            yaml_data = yaml.safe_load(f)
        source_class_names = [str(n).lower() for n in yaml_data.get("names", [])]

        for split in ["train", "valid", "test"]:
            img_dir = os.path.join(src_path, split, "images")
            lbl_dir = os.path.join(src_path, split, "labels")
            if not os.path.exists(img_dir) or not os.path.exists(lbl_dir):
                continue

            img_files = sorted(glob.glob(os.path.join(img_dir, "*.*")))
            for img_path in img_files:
                if not img_path.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                    continue

                base_name = os.path.splitext(os.path.basename(img_path))[0]
                lbl_path = os.path.join(lbl_dir, base_name + ".txt")
                if not os.path.exists(lbl_path):
                    continue

                try:
                    with Image.open(img_path) as full_img:
                        img_w, img_h = full_img.size
                        full_img_rgb = full_img.convert("RGB")

                        with open(lbl_path, "r") as lf:
                            lines = lf.readlines()

                        # Find the largest bounding box for this image to pick the single best representative crop
                        best_box = None
                        best_area = 0
                        best_target_cls = None

                        for line in lines:
                            parts = line.strip().split()
                            if len(parts) < 5:
                                continue
                            cls_id = int(parts[0])
                            if cls_id >= len(source_class_names):
                                continue

                            src_cname = source_class_names[cls_id]
                            if src_cname not in class_map:
                                continue

                            target_cls = class_map[src_cname]
                            if source_counts[target_cls] >= TARGET_PER_CLASS:
                                continue

                            xc, yc, w, h = map(float, parts[1:5])
                            bw = int(w * img_w)
                            bh = int(h * img_h)
                            area = bw * bh

                            if bw < MIN_CROP_DIM or bh < MIN_CROP_DIM:
                                continue

                            if area > best_area:
                                best_area = area
                                best_box = (xc, yc, w, h)
                                best_target_cls = target_cls

                        # If a valid box was found, extract with 10% context padding (ONE CROP PER SOURCE IMAGE)
                        if best_box and best_target_cls and source_counts[best_target_cls] < TARGET_PER_CLASS:
                            xc, yc, w, h = best_box
                            # 10% padding to preserve full animal context
                            pad_w = w * 0.10
                            pad_h = h * 0.10
                            xmin = max(0, int((xc - (w / 2 + pad_w)) * img_w))
                            ymin = max(0, int((yc - (h / 2 + pad_h)) * img_h))
                            xmax = min(img_w, int((xc + (w / 2 + pad_w)) * img_w))
                            ymax = min(img_h, int((yc + (h / 2 + pad_h)) * img_h))

                            if xmax > xmin and ymax > ymin:
                                crop = full_img_rgb.crop((xmin, ymin, xmax, ymax))
                                h_val = get_image_hash(crop)
                                if h_val not in seen_hashes:
                                    seen_hashes.add(h_val)
                                    target_cls_dir = os.path.join(processed_dir, best_target_cls)
                                    os.makedirs(target_cls_dir, exist_ok=True)
                                    # Unique file name tagged by source image ID
                                    save_name = f"{tag}_{split}_{base_name}_single.jpg"
                                    save_path = os.path.join(target_cls_dir, save_name)
                                    crop.save(save_path, "JPEG", quality=92)
                                    source_counts[best_target_cls] += 1

                except Exception as e:
                    pass

    logger.info("=== SANITIZED DATASET FINAL SUMMARY ===")
    total_samples = 0
    for cls in TARGET_CLASSES:
        cnt = source_counts[cls]
        total_samples += cnt
        manifest["total_images_per_class"][cls] = cnt
        logger.info(f"  {cls:10s}: {cnt:4d} 100% unique source images")
    logger.info(f"Total Unique Images across 12 classes: {total_samples}")

    manifest_path = os.path.join(processed_dir, "sanitization_manifest.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    logger.info(f"Sanitization manifest written to {manifest_path}")

if __name__ == "__main__":
    sanitize_and_prepare()
