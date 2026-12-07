# Animal Injury Detection Model (YOLOv8n) - Final Evaluation Report

## Model Overview
- **Architecture:** YOLOv8n (Nano) Object Detector
- **Status:** Training Completed (10/10 Epochs, Resumed from Checkpoint)
- **Target Classes:** `bleeding`, `cut`, `fracture`, `infection`
- **Dataset:** Roboflow `ksvss-workspace-jko8r/animal-injury-detection-tfejm/9` (CC BY 4.0)
- **Checkpoint Location:** `C:\Users\Lenovo\OneDrive\Desktop\PROJECT\animal-rescue-alert\backend\app\ml\injury_model\best.pt`

## Held-Out Test Set Performance (58 Unseen Scenes, 174 Images)

### Overall Summary Metrics
| Metric | Score | Percentage |
|---|---|---|
| **Precision (Mean)** | 0.2153 | 21.5% |
| **Recall (Mean)** | 0.2710 | 27.1% |
| **mAP@50** | 0.1709 | 17.1% |
| **mAP@50-95** | 0.0490 | 4.9% |

### Per-Class Breakdown
| Class | Precision | Recall | mAP@50 | mAP@50-95 |
|---|---|---|---|---|
| **Bleeding** | 0.3599 | 0.5556 | 0.3591 | 0.1037 |
| **Cut** | 0.2570 | 0.2500 | 0.1465 | 0.0394 |
| **Fracture** | 0.1657 | 0.2000 | 0.1182 | 0.0330 |
| **Infection** | 0.0785 | 0.0784 | 0.0597 | 0.0198 |

### Inference Latency (Intel Core i5 CPU)
- Preprocessing: **1.4 ms**
- Inference: **47.54 ms**
- Postprocessing: **1.24 ms**
- **Total Latency:** **~50.18 ms per image**

## Verification & Isolation
- **Data Leakage:** Verified 0 scene overlap between training and testing.
- **Species Classifier Intact:** `backend/app/ml/model/animal_classifier.pth` (96.69% accuracy) remains unmodified.
- **Production Status:** The candidate model remains unlinked from production frontend and backend routes.
