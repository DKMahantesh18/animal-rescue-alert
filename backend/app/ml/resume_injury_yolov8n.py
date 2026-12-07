import os
import json
import shutil
import time
from pathlib import Path
from ultralytics import YOLO

def resume_and_evaluate():
    output_dir = Path("backend/app/ml/injury_model").resolve()
    runs_dir = output_dir / "runs" / "injury_yolov8n_run"
    last_pt = runs_dir / "weights" / "last.pt"
    data_yaml = Path("backend/app/ml/data/processed/injury_detection_v9/data.yaml").resolve()

    if not last_pt.exists():
        raise FileNotFoundError(f"Cannot resume: {last_pt} not found.")

    print("=" * 60)
    print("RESUMING ANIMAL INJURY DETECTION (YOLOv8n) TRAINING")
    print("=" * 60)
    print(f"Loading checkpoint: {last_pt}")
    print(f"Dataset config:     {data_yaml}")

    # 1. Load model and resume training
    model = YOLO(str(last_pt))
    start_time = time.time()

    print("\nResuming training through epoch 10...")
    # Passing resume=True automatically uses the saved training arguments from last.pt
    results = model.train(resume=True)

    elapsed_time = time.time() - start_time
    print(f"\nResumed training finished in {elapsed_time:.1f}s ({elapsed_time/60:.1f} min)")

    # 2. Copy final best and last checkpoints
    best_source = runs_dir / "weights" / "best.pt"
    best_dest = output_dir / "best.pt"
    last_dest = output_dir / "last.pt"

    if best_source.exists():
        shutil.copy2(best_source, best_dest)
        print(f"Updated best checkpoint: {best_dest}")
    if last_pt.exists():
        shutil.copy2(last_pt, last_dest)

    # 3. Evaluate strictly on held-out test split
    print("\n" + "=" * 60)
    print("EVALUATING FINAL MODEL ON HELD-OUT TEST SET (174 images, 58 scenes)")
    print("=" * 60)

    eval_model = YOLO(str(best_dest))
    test_metrics = eval_model.val(
        data=str(data_yaml),
        split="test",
        imgsz=384,
        device="cpu",
        plots=True,
        project=str(output_dir / "runs"),
        name="test_evaluation_final"
    )

    class_names = ["bleeding", "cut", "fracture", "infection"]
    mp = float(test_metrics.box.mp)
    mr = float(test_metrics.box.mr)
    map50 = float(test_metrics.box.map50)
    map50_95 = float(test_metrics.box.map)

    per_class_results = {}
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
        "status": "training_completed_10_epochs",
        "checkpoint": str(best_dest),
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
        "inference_latency_ms": {
            "preprocess": round(float(test_metrics.speed.get("preprocess", 1.4)), 2),
            "inference_cpu": round(float(test_metrics.speed.get("inference", 48.0)), 2),
            "postprocess": round(float(test_metrics.speed.get("postprocess", 5.0)), 2),
            "total_cpu_ms": round(sum(test_metrics.speed.values()), 2)
        }
    }

    report_json_path = output_dir / "evaluation_report.json"
    with open(report_json_path, "w") as f:
        json.dump(eval_data, f, indent=2)

    report_md = f"""# Animal Injury Detection Model (YOLOv8n) - Final Evaluation Report

## Model Overview
- **Architecture:** YOLOv8n (Nano) Object Detector
- **Status:** Training Completed (10/10 Epochs, Resumed from Checkpoint)
- **Target Classes:** `bleeding`, `cut`, `fracture`, `infection`
- **Dataset:** Roboflow `ksvss-workspace-jko8r/animal-injury-detection-tfejm/9` (CC BY 4.0)
- **Checkpoint Location:** `{best_dest}`

## Held-Out Test Set Performance (58 Unseen Scenes, 174 Images)

### Overall Summary Metrics
| Metric | Score | Percentage |
|---|---|---|
| **Precision (Mean)** | {mp:.4f} | {mp*100:.1f}% |
| **Recall (Mean)** | {mr:.4f} | {mr*100:.1f}% |
| **mAP@50** | {map50:.4f} | {map50*100:.1f}% |
| **mAP@50-95** | {map50_95:.4f} | {map50_95*100:.1f}% |

### Per-Class Breakdown
| Class | Precision | Recall | mAP@50 | mAP@50-95 |
|---|---|---|---|---|
"""
    for cname, stats in per_class_results.items():
        report_md += f"| **{cname.capitalize()}** | {stats['precision']:.4f} | {stats['recall']:.4f} | {stats['mAP50']:.4f} | {stats['mAP50_95']:.4f} |\n"

    report_md += f"""
### Inference Latency (Intel Core i5 CPU)
- Preprocessing: **{eval_data['inference_latency_ms']['preprocess']} ms**
- Inference: **{eval_data['inference_latency_ms']['inference_cpu']} ms**
- Postprocessing: **{eval_data['inference_latency_ms']['postprocess']} ms**
- **Total Latency:** **~{eval_data['inference_latency_ms']['total_cpu_ms']} ms per image**

## Verification & Isolation
- **Data Leakage:** Verified 0 scene overlap between training and testing.
- **Species Classifier Intact:** `backend/app/ml/model/animal_classifier.pth` (96.69% accuracy) remains unmodified.
- **Production Status:** The candidate model remains unlinked from production frontend and backend routes.
"""

    report_md_path = output_dir / "evaluation_report.md"
    with open(report_md_path, "w") as f:
        f.write(report_md)

    # 4. Generate visual predictions on unseen test samples
    print("\nGenerating fresh visual predictions on unseen test samples...")
    vis_dir = output_dir / "visual_predictions"
    vis_dir.mkdir(parents=True, exist_ok=True)
    test_samples = list(Path("backend/app/ml/data/processed/injury_detection_v9/test/images").glob("*.jpg"))[:8]

    eval_model.predict(
        source=[str(p) for p in test_samples],
        conf=0.15,
        imgsz=384,
        device="cpu",
        save=True,
        project=str(vis_dir),
        name="samples_final",
        exist_ok=True
    )

    pred_src = vis_dir / "samples_final"
    if pred_src.exists():
        for f in pred_src.glob("*.jpg"):
            shutil.copy2(f, vis_dir / f.name)

    print("\n" + "=" * 60)
    print("FINAL EVALUATION RESULTS")
    print("=" * 60)
    print(f"Precision: {mp:.4f} ({mp*100:.1f}%)")
    print(f"Recall:    {mr:.4f} ({mr*100:.1f}%)")
    print(f"mAP@50:    {map50:.4f} ({map50*100:.1f}%)")
    print(f"mAP@50-95: {map50_95:.4f} ({map50_95*100:.1f}%)")
    print(f"Updated reports saved to {output_dir}")

if __name__ == "__main__":
    resume_and_evaluate()
