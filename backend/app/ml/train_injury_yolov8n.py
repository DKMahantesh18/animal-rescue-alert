import argparse
import json
import shutil
import time
from pathlib import Path
from ultralytics import YOLO

def train_and_evaluate_injury_model(epochs: int = 10):
    data_yaml = Path("backend/app/ml/data/processed/injury_detection_v9/data.yaml").resolve()
    output_dir = Path("backend/app/ml/injury_model").resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("ANIMAL INJURY DETECTION - YOLOv8s TRAINING PIPELINE")
    print("=" * 60)
    print(f"Dataset config: {data_yaml}")
    print(f"Output directory: {output_dir}")

    class_names = ["bleeding", "cut", "fracture", "infection"]

    # 1. Save Class Mapping
    class_mapping = {
        "classes": class_names,
        "num_classes": len(class_names),
        "id_to_name": {i: name for i, name in enumerate(class_names)},
        "name_to_id": {name: i for i, name in enumerate(class_names)},
        "task": "object_detection",
        "supported_features": ["bounding_boxes", "confidence_scores", "injury_types"],
        "unsupported_features": ["anatomical_body_parts", "species_classification"],
        "source_dataset": "ksvss-workspace-jko8r/animal-injury-detection-tfejm/9",
        "license": "CC BY 4.0"
    }

    class_mapping_path = output_dir / "injury_classes.json"
    with open(class_mapping_path, "w") as f:
        json.dump(class_mapping, f, indent=2)
    print(f"Saved class mapping to: {class_mapping_path}")

    # 2. Save Training Configuration
    config = {
        "base_model": "yolov8s.pt",
        "dataset_yaml": str(data_yaml),
        "imgsz": 384,
        "epochs": epochs,
        "batch_size": 16,
        "device": "cpu",
        "optimizer": "auto",
        "lr0": 0.01,
        "patience": 20,
        "hsv_h": 0.015,
        "workers": 2,
        "cache": True,
        "seed": 42
    }
    config_path = output_dir / "training_config.json"
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)

    # 3. Initialize from pretrained weights
    print(f"\nLoading pretrained base model: {config['base_model']}")
    model = YOLO(config["base_model"])

    # 4. Train Model
    start_time = time.time()
    runs_dir = output_dir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nStarting training on 807 train images (267 unique scenes) for {config['epochs']} epochs at imgsz={config['imgsz']}...")
    model.train(
        data=str(data_yaml),
        epochs=config["epochs"],
        imgsz=config["imgsz"],
        batch=config["batch_size"],
        device=config["device"],
        project=str(runs_dir),
        name="injury_yolov8s_run",
        patience=config["patience"],
        hsv_h=config["hsv_h"],
        workers=config["workers"],
        cache=config["cache"],
        seed=config["seed"],
        plots=True,
        exist_ok=True
    )

    elapsed_time = time.time() - start_time
    print(f"\nTraining completed in {elapsed_time:.1f}s ({elapsed_time/60:.1f} min)")

    # 5. Locate and Save Best Checkpoint
    train_run_dir = Path(model.trainer.save_dir)
    best_pt_source = train_run_dir / "weights" / "best.pt"
    best_pt_dest = output_dir / "best.pt"
    last_pt_source = train_run_dir / "weights" / "last.pt"
    last_pt_dest = output_dir / "last.pt"

    if best_pt_source.exists():
        shutil.copy2(best_pt_source, best_pt_dest)
        print(f"Saved best checkpoint to: {best_pt_dest}")
    if last_pt_source.exists():
        shutil.copy2(last_pt_source, last_pt_dest)

    # 6. Evaluate strictly on held-out test split (174 images, 58 unique scenes)
    print("\n" + "=" * 60)
    print("EVALUATING MODEL ON HELD-OUT TEST SPLIT (174 images)")
    print("=" * 60)

    best_model = YOLO(str(best_pt_dest))
    test_metrics = best_model.val(
        data=str(data_yaml),
        split="test",
        imgsz=config["imgsz"],
        device=config["device"],
        plots=True,
        project=str(runs_dir),
        name="test_evaluation"
    )

    # 7. Extract detailed metrics
    mp = float(test_metrics.box.mp)       # Mean Precision
    mr = float(test_metrics.box.mr)       # Mean Recall
    map50 = float(test_metrics.box.map50) # mAP @ 0.50
    map50_95 = float(test_metrics.box.map) # mAP @ 0.50:0.95

    # Per-class metrics
    per_class_results = {}
    class_indices = list(range(len(class_names)))
    
    # test_metrics.box.p, .r, .ap50, .ap
    p_per_class = test_metrics.box.p
    r_per_class = test_metrics.box.r
    ap50_per_class = test_metrics.box.ap50
    ap_per_class = test_metrics.box.ap

    for i, cname in enumerate(class_names):
        per_class_results[cname] = {
            "class_id": i,
            "precision": round(float(p_per_class[i]), 4) if i < len(p_per_class) else None,
            "recall": round(float(r_per_class[i]), 4) if i < len(r_per_class) else None,
            "mAP50": round(float(ap50_per_class[i]), 4) if i < len(ap50_per_class) else None,
            "mAP50_95": round(float(ap_per_class[i]), 4) if i < len(ap_per_class) else None
        }

    eval_data = {
        "evaluation_split": "test",
        "num_test_images": 174,
        "unique_test_scenes": 58,
        "overall_metrics": {
            "precision": round(mp, 4),
            "recall": round(mr, 4),
            "mAP50": round(map50, 4),
            "mAP50_95": round(map50_95, 4)
        },
        "per_class_metrics": per_class_results,
        "training_time_seconds": round(elapsed_time, 1),
        "checkpoint_path": str(best_pt_dest)
    }

    report_json_path = output_dir / "evaluation_report.json"
    with open(report_json_path, "w") as f:
        json.dump(eval_data, f, indent=2)

    # 8. Generate Markdown Report
    report_md = f"""# Animal Injury Detection Model - Evaluation Report

## Model Overview
- **Model Architecture:** YOLOv8s (Small) Object Detector
- **Target Task:** Locating & classifying visible animal injuries (`bleeding`, `cut`, `fracture`, `infection`)
- **Dataset:** Roboflow `ksvss-workspace-jko8r/animal-injury-detection-tfejm` Version 9 (CC BY 4.0)
- **Data Splitting:** Strict leakage-free grouping by original base image scene
- **Checkpoint Location:** `{best_pt_dest}`

## Held-Out Test Set Performance (58 Unique Scenes, 174 Images)

### Overall Summary Metrics
| Metric | Score | Percentage |
|---|---|---|
| **Precision (Mean)** | {mp:.4f} | {mp*100:.1f}% |
| **Recall (Mean)** | {mr:.4f} | {mr*100:.1f}% |
| **mAP@50** | {map50:.4f} | {map50*100:.1f}% |
| **mAP@50-95** | {map50_95:.4f} | {map50_95*100:.1f}% |

### Per-Class Detailed Breakdown
| Class | Precision | Recall | mAP@50 | mAP@50-95 |
|---|---|---|---|---|
"""
    for cname, stats in per_class_results.items():
        report_md += f"| **{cname.capitalize()}** | {stats['precision']:.4f} | {stats['recall']:.4f} | {stats['mAP50']:.4f} | {stats['mAP50_95']:.4f} |\n"

    report_md += f"""
## Key Capabilities & Limitations
1. **Accurate Wound Bounding Boxes:** The model identifies regions with active bleeding, open lacerations/cuts, limb/bone trauma, and superficial/purulent infections.
2. **Complementary to 12-Class Classifier:** This model operates independently of your existing 12-class animal species classifier (`animal_classifier.pth`). It does NOT classify animal species.
3. **No Anatomical Body-Part Detection:** This dataset does NOT provide anatomical keypoints or body-part labels (e.g. "hind leg", "muzzle"). Predictions are strictly bounded to the injury/lesion region.
4. **Leakage-Free Validation:** Evaluated solely on 58 unseen source scenes (174 images) with zero overlap with the training set.
"""

    report_md_path = output_dir / "evaluation_report.md"
    with open(report_md_path, "w") as f:
        f.write(report_md)

    print("\n" + "=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)
    print(f"Precision:  {mp:.4f} ({mp*100:.1f}%)")
    print(f"Recall:     {mr:.4f} ({mr*100:.1f}%)")
    print(f"mAP@50:     {map50:.4f} ({map50*100:.1f}%)")
    print(f"mAP@50-95:  {map50_95:.4f} ({map50_95*100:.1f}%)")
    print(f"Saved JSON report: {report_json_path}")
    print(f"Saved Markdown report: {report_md_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train and evaluate the animal injury detector.")
    parser.add_argument("--epochs", type=int, default=10)
    train_and_evaluate_injury_model(epochs=parser.parse_args().epochs)
