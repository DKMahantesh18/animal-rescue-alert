import os
import shutil
import urllib3
import requests
from pathlib import Path
from dotenv import load_dotenv

# Disable SSL verification warnings if necessary for local Windows root certs
urllib3.disable_warnings()
orig_send = requests.Session.send
def patched_send(self, request, **kwargs):
    kwargs['verify'] = False
    return orig_send(self, request, **kwargs)
requests.Session.send = patched_send

def download_dataset():
    load_dotenv('backend/.env')
    api_key = os.getenv('ROBOFLOW_API_KEY')
    if not api_key:
        raise ValueError("ROBOFLOW_API_KEY not found in backend/.env")

    target_dir = Path("backend/app/ml/data/raw/roboflow_injury_v9")
    target_dir.mkdir(parents=True, exist_ok=True)

    print("Connecting to Roboflow...")
    from roboflow import Roboflow
    rf = Roboflow(api_key=api_key)
    workspace = rf.workspace("ksvss-workspace-jko8r")
    project = workspace.project("animal-injury-detection-tfejm")
    v9 = project.version(9)

    print("Downloading Version 9 in YOLOv8 format...")
    # Roboflow version.download downloads into a folder.
    # Note: we can specify location=str(target_dir.resolve())
    dataset = v9.download("yolov8", location=str(target_dir.resolve()), overwrite=True)
    print(f"Download completed successfully to: {dataset.location}")

    # Verify key files
    files = list(target_dir.rglob("*"))
    print(f"Total files in {target_dir}: {len(files)}")
    images = [f for f in files if f.suffix.lower() in ['.jpg', '.jpeg', '.png']]
    labels = [f for f in files if f.suffix.lower() == '.txt' and f.name != 'README.dataset.txt']
    print(f"Total images found: {len(images)}")
    print(f"Total label files found: {len(labels)}")

    # Check for data.yaml and README / license
    data_yaml = list(target_dir.glob("*.yaml")) + list(target_dir.glob("*.yml"))
    print(f"YAML config files found: {[f.name for f in data_yaml]}")
    readme_files = [f.name for f in target_dir.glob("*.txt") or target_dir.glob("*.md")]
    print(f"Attribution / documentation files: {readme_files}")

if __name__ == "__main__":
    download_dataset()
