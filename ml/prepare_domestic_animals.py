"""
Data Extraction, Cleaning, and Standardization Script for 12 Domestic Animal Classes.

Target Classes:
1. Buffalo
2. Cat
3. Chicken
4. Cow
5. Dog
6. Donkey
7. Duck
8. Goat
9. Horse
10. Pig
11. Rabbit
12. Sheep

Sources:
- Existing: ml/datasets/processed/ (Cat, Dog, Cow)
- Roboflow Dataset 1: ml/datasets/raw/roboflow/ds1_livestock_animals (YOLOv8)
- Roboflow Dataset 3: ml/datasets/raw/roboflow/ds3_animals_almfn (YOLOv8)
- Roboflow Donkey: ml/datasets/raw/roboflow/donkey (YOLOv8)
"""

import os
import glob
import hashlib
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
    # Dataset 1: ds1_livestock_animals
    # names: ['Bull', 'Cattle', 'Chicken', 'Duck', 'Goat', 'Goldfish', 'Goose', 'Hamster', 'Horse', 'Mule', 'Pig', 'Rabbit', 'Sheep']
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
    # Dataset 3: ds3_animals_almfn
    # names: ['0', 'Buffalo', 'Chicken', 'Cow', 'Goat', 'Pig', 'Sheep', 'cat', 'dog', 'horse']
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
    # Donkey dataset
    "donkey": {
        "donkey": "Donkey"
    }
}

MAX_PER_CLASS = 140  # Balanced target per class (matches existing Cat: 160, Cow: 166, Dog: 104)
MIN_CROP_DIM = 45   # Minimum bounding box width and height in pixels

def get_image_hash(img: Image.Image) -> str:
    # Resize small thumbnail for fast hash comparison
    thumb = img.resize((32, 32)).convert("L")
    return hashlib.md5(thumb.tobytes()).hexdigest()

def process_and_balance_datasets(
    processed_dir: str = "ml/datasets/processed",
    backup_existing: bool = True
):
    logger.info("Starting dataset preparation for 12 domestic animal classes...")
    os.makedirs(processed_dir, exist_ok=True)
    
    seen_hashes = set()
    class_counts = defaultdict(int)

    # 1. First, preserve existing Cat, Dog, and Cow images from processed_dir
    for cls in ["Cat", "Dog", "Cow"]:
        cls_dir = os.path.join(processed_dir, cls)
        if os.path.exists(cls_dir):
            for fname in os.listdir(cls_dir):
                fpath = os.path.join(cls_dir, fname)
                if os.path.isfile(fpath) and fname.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                    try:
                        with Image.open(fpath) as img:
                            img_rgb = img.convert("RGB")
                            h = get_image_hash(img_rgb)
                            if h not in seen_hashes:
                                seen_hashes.add(h)
                                class_counts[cls] += 1
                    except Exception as e:
                        logger.warning(f"Error reading existing image {fpath}: {e}")

    logger.info(f"Existing images retained: Cat={class_counts['Cat']}, Dog={class_counts['Dog']}, Cow={class_counts['Cow']}")

    # 2. Extract and crop from Roboflow YOLO sources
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
            logger.warning(f"Source directory missing: {src_path}")
            continue

        yaml_path = os.path.join(src_path, "data.yaml")
        if not os.path.exists(yaml_path):
            logger.warning(f"data.yaml missing in {src_path}")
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

                        for box_idx, line in enumerate(lines):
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
                            if class_counts[target_cls] >= MAX_PER_CLASS:
                                continue  # Class already adequately represented

                            # Parse coordinates
                            xc, yc, w, h = map(float, parts[1:5])
                            bw = int(w * img_w)
                            bh = int(h * img_h)

                            if bw < MIN_CROP_DIM or bh < MIN_CROP_DIM:
                                continue  # Skip tiny noise boxes

                            xmin = max(0, int((xc - w / 2) * img_w))
                            ymin = max(0, int((yc - h / 2) * img_h))
                            xmax = min(img_w, int((xc + w / 2) * img_w))
                            ymax = min(img_h, int((yc + h / 2) * img_h))

                            if xmax <= xmin or ymax <= ymin:
                                continue

                            crop = full_img_rgb.crop((xmin, ymin, xmax, ymax))
                            crop_hash = get_image_hash(crop)
                            if crop_hash in seen_hashes:
                                continue
                            seen_hashes.add(crop_hash)

                            target_cls_dir = os.path.join(processed_dir, target_cls)
                            os.makedirs(target_cls_dir, exist_ok=True)
                            save_name = f"{tag}_{split}_{base_name}_crop{box_idx}.jpg"
                            save_path = os.path.join(target_cls_dir, save_name)
                            crop.save(save_path, "JPEG", quality=92)

                            class_counts[target_cls] += 1

                except Exception as e:
                    logger.warning(f"Error processing {img_path}: {e}")

    logger.info("=== FINAL PROCESSED DATASET COUNTS ===")
    total_imgs = 0
    for cls in TARGET_CLASSES:
        count = class_counts[cls]
        total_imgs += count
        logger.info(f"  {cls:10s}: {count:4d} images")
    logger.info(f"Total Usable Images across 12 classes: {total_imgs}")

if __name__ == "__main__":
    process_and_balance_datasets()
