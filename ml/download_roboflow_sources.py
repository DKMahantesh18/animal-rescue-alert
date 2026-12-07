"""
Automated downloader for specified Roboflow Universe datasets.
Saves to ml/datasets/raw/roboflow/
Maintains a detailed manifest.json.
"""
import os
import sys
import ssl
import urllib3
import requests
import json
import logging
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Windows SSL verification handling
ssl._create_default_https_context = ssl._create_unverified_context
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
original_request = requests.Session.request
def unverified_request(self, method, url, **kwargs):
    kwargs['verify'] = False
    return original_request(self, method, url, **kwargs)
requests.Session.request = unverified_request

load_dotenv('backend/.env')
api_key = os.getenv('ROBOFLOW_API_KEY')
if not api_key:
    logger.error("ROBOFLOW_API_KEY missing in backend/.env")
    sys.exit(1)

from roboflow import Roboflow
rf = Roboflow(api_key=api_key)

raw_base_dir = os.path.join("ml", "datasets", "raw", "roboflow")
os.makedirs(raw_base_dir, exist_ok=True)

manifest_path = os.path.join(raw_base_dir, "manifest.json")
manifest = {
    "datasets": []
}

# 1. Dataset 1: puja-qtyyb/livestock_animals
ds1_dir = os.path.join(raw_base_dir, "ds1_livestock_animals")
logger.info("Processing Dataset 1: puja-qtyyb/livestock_animals...")
ds1_entry = {
    "id": "ds1",
    "name": "Livestock Animals",
    "url": "https://universe.roboflow.com/puja-qtyyb/livestock_animals",
    "workspace": "puja-qtyyb",
    "project": "livestock_animals",
    "version": 1,
    "license": "CC BY 4.0",
    "status": "pending",
    "image_count": 3228,
    "classes": ["Bull", "Cattle", "Chicken", "Duck", "Goat", "Goldfish", "Goose", "Hamster", "Horse", "Mule", "Pig", "Rabbit", "Sheep"],
    "download_dir": ds1_dir
}

try:
    if os.path.exists(ds1_dir) and len(os.listdir(ds1_dir)) > 0:
        logger.info(f"Dataset 1 already downloaded at {ds1_dir}")
        ds1_entry["status"] = "downloaded"
    else:
        p1 = rf.workspace("puja-qtyyb").project("livestock_animals")
        p1.version(1).download("yolov8", location=ds1_dir, overwrite=True)
        ds1_entry["status"] = "downloaded"
        logger.info(f"Dataset 1 downloaded successfully to {ds1_dir}")
except Exception as e:
    logger.error(f"Failed to download Dataset 1: {e}")
    ds1_entry["status"] = f"error: {str(e)}"

manifest["datasets"].append(ds1_entry)

# 2. Dataset 2: ng-wei-xiang/buffalo-dataset
logger.info("Processing Dataset 2: ng-wei-xiang/buffalo-dataset...")
ds2_entry = {
    "id": "ds2",
    "name": "Buffalo Dataset",
    "url": "https://universe.roboflow.com/ng-wei-xiang/buffalo-dataset",
    "workspace": "ng-wei-xiang",
    "project": "buffalo-dataset",
    "version": None,
    "license": "CC BY 4.0",
    "status": "unavailable_no_version (author uploaded 200 images but generated 0 versions/exports)",
    "image_count": 200,
    "classes": ["buffalo"],
    "download_dir": None
}
manifest["datasets"].append(ds2_entry)

# 3. Dataset 3: capstone-n2tps/animals-almfn
ds3_dir = os.path.join(raw_base_dir, "ds3_animals_almfn")
logger.info("Processing Dataset 3: capstone-n2tps/animals-almfn...")
ds3_entry = {
    "id": "ds3",
    "name": "Animals Dataset",
    "url": "https://universe.roboflow.com/capstone-n2tps/animals-almfn",
    "workspace": "capstone-n2tps",
    "project": "animals-almfn",
    "version": 2,
    "license": "CC BY 4.0",
    "status": "pending",
    "image_count": 2989,
    "classes": ["Buffalo", "Chicken", "Cow", "Goat", "Pig", "Sheep", "cat", "dog", "horse"],
    "download_dir": ds3_dir
}

try:
    if os.path.exists(ds3_dir) and len(os.listdir(ds3_dir)) > 0:
        logger.info(f"Dataset 3 already downloaded at {ds3_dir}")
        ds3_entry["status"] = "downloaded"
    else:
        p3 = rf.workspace("capstone-n2tps").project("animals-almfn")
        p3.version(2).download("yolov8", location=ds3_dir, overwrite=True)
        ds3_entry["status"] = "downloaded"
        logger.info(f"Dataset 3 downloaded successfully to {ds3_dir}")
except Exception as e:
    logger.error(f"Failed to download Dataset 3: {e}")
    ds3_entry["status"] = f"error: {str(e)}"

manifest["datasets"].append(ds3_entry)

# Write manifest
with open(manifest_path, "w") as f:
    json.dump(manifest, f, indent=2)

logger.info(f"Manifest written to {manifest_path}")
