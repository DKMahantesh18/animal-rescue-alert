import os
import shutil
import random
from pathlib import Path
from collections import defaultdict, Counter
import yaml
from PIL import Image

def dhash(image, hash_size=8):
    """Calculates difference hash (dHash) for perceptual image comparison."""
    resized = image.convert('L').resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(resized.getdata())
    diff = []
    for row in range(hash_size):
        for col in range(hash_size):
            pixel_left = pixels[row * (hash_size + 1) + col]
            pixel_right = pixels[row * (hash_size + 1) + col + 1]
            diff.append(pixel_left > pixel_right)
    decimal_value = 0
    hex_string = []
    for index, value in enumerate(diff):
        if value:
            decimal_value += 2 ** (index % 8)
        if (index % 8) == 7:
            hex_string.append(hex(decimal_value)[2:].rjust(2, '0'))
            decimal_value = 0
    return ''.join(hex_string)

def parse_and_clean_yolo_label(lbl_path):
    """
    Parses YOLO label line. If line is a polygon (more than 4 coords),
    converts it to a bounding box [xc, yc, w, h] clamped to [0, 1].
    """
    clean_lines = []
    if not lbl_path.exists():
        return clean_lines

    with open(lbl_path, 'r') as f:
        lines = [l.strip() for l in f if l.strip()]

    for line in lines:
        parts = line.split()
        if len(parts) < 5:
            continue
        cls_id = int(parts[0])
        coords = [float(x) for x in parts[1:]]

        if len(coords) == 4:
            xc, yc, w, h = coords
            # Clamp box
            xc = max(0.0, min(1.0, xc))
            yc = max(0.0, min(1.0, yc))
            w = max(0.001, min(1.0, w))
            h = max(0.001, min(1.0, h))
            clean_lines.append(f"{cls_id} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}")
        else:
            # Polygon: x1, y1, x2, y2, ...
            xs = coords[0::2]
            ys = coords[1::2]
            if xs and ys:
                x_min = max(0.0, min(1.0, min(xs)))
                x_max = max(0.0, min(1.0, max(xs)))
                y_min = max(0.0, min(1.0, min(ys)))
                y_max = max(0.0, min(1.0, max(ys)))
                w = max(0.001, min(1.0, x_max - x_min))
                h = max(0.001, min(1.0, y_max - y_min))
                xc = max(0.0, min(1.0, x_min + w / 2))
                yc = max(0.0, min(1.0, y_min + h / 2))
                clean_lines.append(f"{cls_id} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}")

    return clean_lines

def prepare_leakage_free_dataset(seed=42):
    random.seed(seed)
    raw_dir = Path("backend/app/ml/data/raw/roboflow_injury_v9/train")
    processed_dir = Path("backend/app/ml/data/processed/injury_detection_v9")

    # Clean existing processed dir if needed
    if processed_dir.exists():
        shutil.rmtree(processed_dir)
    processed_dir.mkdir(parents=True, exist_ok=True)

    img_dir = raw_dir / "images"
    lbl_dir = raw_dir / "labels"

    # 1. Group images by base filename (before .rf.)
    groups = defaultdict(list)
    images = list(img_dir.glob("*.jpg"))
    print(f"Total raw images: {len(images)}")

    for img_path in images:
        base_id = img_path.name.split('.rf.')[0]
        lbl_path = lbl_dir / f"{img_path.stem}.txt"
        groups[base_id].append((img_path, lbl_path))

    print(f"Grouped into {len(groups)} unique source base images.")

    # 2. Check perceptual hashes on base representatives to detect cross-group duplicates
    print("Computing perceptual hashes on base images...")
    hash_to_bases = defaultdict(list)
    base_primary_class = {}

    for base_id, items in groups.items():
        first_img, first_lbl = items[0]
        try:
            with Image.open(first_img) as im:
                h = dhash(im)
                hash_to_bases[h].append(base_id)
        except Exception as e:
            pass

        # Identify primary class in this group for stratified splitting
        classes = []
        for _, lbl_path in items:
            clean = parse_and_clean_yolo_label(lbl_path)
            for c_line in clean:
                classes.append(int(c_line.split()[0]))
        if classes:
            primary_c = Counter(classes).most_common(1)[0][0]
        else:
            primary_c = 0
        base_primary_class[base_id] = primary_c

    # Report near-exact duplicates across base names if any
    duplicates = {h: b for h, b in hash_to_bases.items() if len(b) > 1}
    print(f"Perceptual duplicate hash collisions found across base IDs: {len(duplicates)}")

    # 3. Stratify base groups into Train (70%), Val (15%), Test (15%)
    class_to_bases = defaultdict(list)
    for base_id, cls in base_primary_class.items():
        class_to_bases[cls].append(base_id)

    train_bases = set()
    val_bases = set()
    test_bases = set()

    for cls, b_list in class_to_bases.items():
        random.shuffle(b_list)
        n = len(b_list)
        n_val = max(1, int(round(n * 0.15)))
        n_test = max(1, int(round(n * 0.15)))
        n_train = n - n_val - n_test

        v_set = b_list[:n_val]
        t_set = b_list[n_val:n_val + n_test]
        tr_set = b_list[n_val + n_test:]

        val_bases.update(v_set)
        test_bases.update(t_set)
        train_bases.update(tr_set)

    print(f"Base image split: Train={len(train_bases)}, Val={len(val_bases)}, Test={len(test_bases)}")

    # 4. Copy and write normalized labels
    split_map = {
        'train': train_bases,
        'val': val_bases,
        'test': test_bases
    }

    counts = Counter()
    class_counts_per_split = {s: Counter() for s in split_map}

    for split_name, base_set in split_map.items():
        dest_img_dir = processed_dir / split_name / "images"
        dest_lbl_dir = processed_dir / split_name / "labels"
        dest_img_dir.mkdir(parents=True, exist_ok=True)
        dest_lbl_dir.mkdir(parents=True, exist_ok=True)

        for base_id in base_set:
            for img_path, lbl_path in groups[base_id]:
                # Copy image
                shutil.copy2(img_path, dest_img_dir / img_path.name)

                # Parse, clean, clamp label and save
                clean_lines = parse_and_clean_yolo_label(lbl_path)
                dest_lbl_file = dest_lbl_dir / f"{img_path.stem}.txt"
                with open(dest_lbl_file, 'w') as out_f:
                    for cl in clean_lines:
                        out_f.write(cl + "\n")
                        cls_idx = int(cl.split()[0])
                        class_counts_per_split[split_name][cls_idx] += 1

                counts[split_name] += 1

    print("\nDataset split image counts:")
    for s, c in counts.items():
        print(f"  {s}: {c} images")

    print("\nBounding box counts per class in each split:")
    class_names = ['bleeding', 'cut', 'fracture', 'infection']
    for s in split_map:
        print(f"  Split: {s}")
        for cid, cname in enumerate(class_names):
            print(f"    {cname} (class {cid}): {class_counts_per_split[s][cid]} boxes")

    # 5. Create data.yaml
    data_yaml_content = {
        'path': str(processed_dir.resolve()).replace('\\', '/'),
        'train': 'train/images',
        'val': 'val/images',
        'test': 'test/images',
        'nc': 4,
        'names': class_names
    }

    yaml_path = processed_dir / "data.yaml"
    with open(yaml_path, 'w') as f:
        yaml.dump(data_yaml_content, f, sort_keys=False)

    print(f"\nwrote dataset config to: {yaml_path}")
    return yaml_path

if __name__ == "__main__":
    prepare_leakage_free_dataset()
