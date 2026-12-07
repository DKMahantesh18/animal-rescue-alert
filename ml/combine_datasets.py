"""
Dataset Label Verification & Merger Script for Dataset 1 + Dataset 3.

- Reads actual YOLO bounding-box annotation .txt files from raw Roboflow downloads.
- Excludes pure 'person' images.
- Maps species classes:
    - 'dog' -> Dog
    - 'cat' -> Cat
    - 'cow', 'buffalo' -> Cow
- Extracts binary injury presence: 'injured' / 'injury' flag -> True / False.
- Copies images into verified class subdirectories in ml/datasets/processed/.
"""

import os
import shutil
import logging
import glob
from collections import defaultdict
from typing import List, Dict, Tuple, Set

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

DATASET_CONFIGS = [
    {
        "name": "ds1_injured_animal",
        "path": os.path.join("ml", "datasets", "raw", "ds1_injured_animal"),
        "class_names": ["buffalo", "cat", "cow", "dog", "injured"]
    },
    {
        "name": "ds3_injured_animal_new",
        "path": os.path.join("ml", "datasets", "raw", "ds3_injured_animal_new"),
        "class_names": ["buffalo", "cat", "cow", "dog", "injury", "person"]
    }
]

TARGET_SPECIES = ["Cat", "Cow", "Dog"]

def parse_yolo_labels(label_file_path: str, class_names: List[str]) -> Tuple[Set[str], bool, bool]:
    """
    Parses a YOLO annotation file and returns:
    (set_of_species, has_injury_flag, has_person_flag)
    """
    species = set()
    has_injury = False
    has_person = False

    if not os.path.exists(label_file_path):
        return species, has_injury, has_person

    with open(label_file_path, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split()
            if not parts:
                continue
            cls_id = int(parts[0])
            if cls_id >= len(class_names):
                continue
            
            cname = class_names[cls_id].lower()
            if cname == "dog":
                species.add("Dog")
            elif cname == "cat":
                species.add("Cat")
            elif cname in ["cow", "buffalo"]:
                species.add("Cow")
            elif cname in ["injured", "injury"]:
                has_injury = True
            elif cname == "person":
                has_person = True

    return species, has_injury, has_person

def verify_and_combine(
    raw_dir: str = "ml/datasets/raw",
    processed_dir: str = "ml/datasets/processed"
):
    logger.info("Parsing YOLO annotation files and reorganizing datasets with verified ground truth...")

    # Clear and recreate target directories
    if os.path.exists(processed_dir):
        shutil.rmtree(processed_dir)
    
    for cls_name in TARGET_SPECIES:
        os.makedirs(os.path.join(processed_dir, cls_name), exist_ok=True)

    stats_by_split = defaultdict(lambda: defaultdict(int))
    total_copied = 0
    filtered_persons = 0
    unlabeled_skipped = 0

    for config in DATASET_CONFIGS:
        ds_path = config["path"]
        class_names = config["class_names"]

        if not os.path.exists(ds_path):
            logger.warning(f"Dataset path not found: {ds_path}")
            continue

        for split in ["train", "valid", "test"]:
            img_dir = os.path.join(ds_path, split, "images")
            lbl_dir = os.path.join(ds_path, split, "labels")

            if not os.path.exists(img_dir):
                continue

            img_files = glob.glob(os.path.join(img_dir, "*.jpg")) + \
                        glob.glob(os.path.join(img_dir, "*.jpeg")) + \
                        glob.glob(os.path.join(img_dir, "*.png"))

            for img_path in img_files:
                base_name = os.path.splitext(os.path.basename(img_path))[0]
                lbl_path = os.path.join(lbl_dir, base_name + ".txt")

                species, has_injury, has_person = parse_yolo_labels(lbl_path, class_names)

                # Filter out pure person images or images with no animals
                if has_person and not species:
                    filtered_persons += 1
                    continue

                if not species:
                    unlabeled_skipped += 1
                    continue

                # Primary species label (if multiple, choose first)
                primary_species = sorted(list(species))[0]

                # Destination file name with dataset prefix to prevent collisions
                unique_name = f"{config['name']}_{split}_{os.path.basename(img_path)}"
                dest_path = os.path.join(processed_dir, primary_species, unique_name)

                shutil.copy2(img_path, dest_path)
                stats_by_split[split][primary_species] += 1
                total_copied += 1

    logger.info(f"Filtered out {filtered_persons} pure person images.")
    logger.info(f"Skipped {unlabeled_skipped} unlabeled/injury-only images without species bounding boxes.")
    logger.info(f"Total verified animal images copied: {total_copied}")

    logger.info("=== PROCESSED DATASET CLASS DISTRIBUTION ===")
    overall_counts = defaultdict(int)
    for split, counts in stats_by_split.items():
        logger.info(f"  Split '{split}': {dict(counts)}")
        for cls_name, count in counts.items():
            overall_counts[cls_name] += count
    logger.info(f"  TOTAL OVERALL: {dict(overall_counts)}")

    return overall_counts

if __name__ == "__main__":
    verify_and_combine()
