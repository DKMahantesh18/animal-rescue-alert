# 🐾 Animal Rescue Alert System

An end-to-end emergency response and tracking platform for stray, injured, and distressed animals. Features real-time geo-location mapping, machine learning-assisted animal species & severity detection, automated alert dispatching, and a dedicated rescue command dashboard.

---

## 🌟 Key Features

- **🚨 Incident Reporting**: Quick form for citizens to report injured or stray animals with geolocation & media upload.
- **🤖 AI Species & Distress Classifier**: Integrated Machine Learning module to automatically infer animal type (dog, cat, wildlife, etc.) and evaluate distress severity.
- **🗺️ Interactive Rescue Map**: Real-time Leaflet map displaying active alerts color-coded by urgency level.
- **🚑 Rescue Command Dashboard**: Operational dashboard for registered rescue teams and shelters to assign tasks, update statuses, and monitor response metrics.
- **📱 Responsive Clean UI**: Built with React, Vite, and modern CSS with smooth animations, mobile-ready layout, and intuitive status timelines.
- **🔒 Secure Authentication**: JWT authentication with Role-Based Access Control (Citizen Reporter, Rescue Team Member, Admin).

---

## 📂 Project Architecture

```
animal-rescue-alert/
├── backend/          # FastAPI REST API, SQLAlchemy DB, JWT Auth, ML Classifier
├── frontend/         # React + Vite application, Leaflet Map, Clean CSS UI
├── ml/               # Machine Learning training scripts, dataset structure & notebooks
├── docs/             # Technical documentation (Architecture, API, DB Design)
└── docker-compose.yml # Containerized full-stack deployment
```

---

## 🚀 Quick Start Guide

### Prerequisites
- **Python** 3.9+
- **Node.js** 18+ & **npm**
- **Docker** & **Docker Compose** (optional)

### 1. Backend Setup
```bash
cd backend
python -m venv venv
# On Windows:
venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```
API Documentation will be available at `http://localhost:8000/docs`.

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Access the application at `http://localhost:5173`.

Accept a request on the device traveling with the team. The dashboard opens **Rescue Navigation** and starts sharing GPS after the team grants location access. The reporter's `/reports/:id` page switches to live tracking when the case is assigned. Both views use the same saved road route and GPS updates. Browser GPS works on localhost or over trusted HTTPS. To test from a phone on the local network, set `RESCUE_HTTPS_CERT` and `RESCUE_HTTPS_KEY` in `frontend/.env.local` to paths for a certificate and a key trusted by the phone, then open the Vite server using the address on the certificate.

Registered active units can claim any number of pending cases within `RESCUE_DISPATCH_RADIUS_KM` (75 km by default), measured from their registered base. Ballari, Bellary, and Belagallu use the same operational name. Each case can be assigned to one unit.

You can sign in as the reporter and rescue team in separate browser tabs. Enable **Start demo 10 seconds after accepting** on the dashboard before accepting a case, or select **Demo Route in 10s** on an assigned case. The navigation screen also offers **Simulate Movement** for an immediate demo and **Stop Simulation** to resume device GPS. Keep the navigation screen open while the demo runs so both maps receive the simulated locations.

### 3. Docker Deployment
Run the entire stack with a single command:
```bash
docker-compose up --build
```

### Free online demo

[Set up the demo on Render](https://render.com/deploy?repo=https://github.com/DKMahantesh18/animal-rescue-alert). Sign in, connect this repository, and review the Blueprint. It defines one **Free** web service that serves both the website and the API.

Use fictional reports and sample photos. Render can clear the demo's database and photos on restart. Use the **Citizen** and **Rescue team** buttons on the sign-in page to try those roles. The hosted admin password is generated in Render under `DEMO_ADMIN_PASSWORD`.

---

## Injury detection

Install Ultralytics in the backend Python environment to enable the included injury checkpoint:

```bash
python -m pip install "ultralytics>=8.4.191,<9"
```

The detector uses a fine-tuned YOLOv8n checkpoint trained on labeled injury scenes, animal photos without an injury annotation, and simulated low-light, blurred, and compressed photos. Inference uses a 0.15 confidence threshold and class-aware non-maximum suppression at 0.45 IoU. When the first pass comes back empty, the detector can retry on a mirrored photo using the same thresholds and map any resulting boxes back onto the original.

Before injury analysis, MobileNetV2 must identify one of its supported species at 75% confidence or higher. For an explicit person check, place the standard COCO `yolov8n.pt` checkpoint in the repository root or `backend/app/ml/model/` and restart FastAPI. When the person checkpoint is unavailable, the species gate runs on its own.

From the repository root, evaluate the active checkpoint on the local held-out split or train an isolated YOLOv8s candidate:

```bash
python backend/app/ml/evaluate_injury_inference.py --split test --sizes 384 --thresholds 0.15 --mirror-threshold 0.15 --weights backend/app/ml/injury_model/phone_augmented.pt
python backend/app/ml/train_injury_candidate.py runs/phone-injury-candidate --epochs 3
```

The candidate command accepts `--weights` for fine-tuning an existing checkpoint. The training scripts use `hsv_h=0.015` and `patience=20`. Set `--epochs` above 20 to give early stopping time to take effect in either injury training script.

In an earlier evaluation using 0.40 confidence and class-agnostic suppression, the checkpoint flagged 4 of 58 labeled injury scenes in the original photos, 5 in the dimmed variants, and 3 in the blurred and compressed variants. It flagged none of the four label-negative scenes in that split.

In an earlier evaluation using 0.125 confidence and a 0.20 mirror threshold, the detector flagged 37 original photos, 36 dimmed variants, and 30 blurred and compressed variants across 58 held-out injury scenes. It flagged six of 24 additional photos screened for visible injury. The correct class appeared in 2 of 14 original infection scenes.

---

## 📖 Technical Documentation

- 📄 [Project Overview](docs/project_overview.md)
- 🏗️ [System Architecture](docs/system_architecture.md)
- 🗄️ [Database Design](docs/database_design.md)
- 🔌 [API Documentation](docs/api_documentation.md)

---

## 🛠️ Tech Stack

- **Backend**: FastAPI, SQLAlchemy, Pydantic v2, PyJWT, Passlib, SQLite/PostgreSQL
- **Frontend**: React 18, Vite, React Router v6, Leaflet / React-Leaflet, Lucide Icons
- **Machine Learning**: PyTorch / Scikit-Learn, Pillow, OpenCV, NumPy
- **Containerization**: Docker, Docker Compose

---

## 📜 License
MIT License - Open for community contribution and animal welfare organizations.
