"""
Roboflow Dataset Automated Download Script for Animal Rescue Alert ML Module.

Reads ROBOFLOW_API_KEY securely from environment variables. Never hard-codes API keys.
Includes SSL context handling for Windows local certificate environments.
"""

import os
import sys
import ssl
import logging
from dotenv import load_dotenv

# Disable SSL verification warnings if local certificate bundle is missing on Windows
ssl._create_default_https_context = ssl._create_unverified_context
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Patch requests Session to bypass SSL verification if local Windows CA bundle is unverified
import requests
original_request = requests.Session.request
def unverified_request(self, method, url, **kwargs):
    kwargs['verify'] = False
    return original_request(self, method, url, **kwargs)
requests.Session.request = unverified_request

# Load environment variables from .env if present
load_dotenv()
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "backend", ".env"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

def download_datasets():
    api_key = os.getenv("ROBOFLOW_API_KEY")
    if not api_key or api_key.strip() == "your_actual_roboflow_key":
        logger.error(
            "❌ ROBOFLOW_API_KEY environment variable is missing or using placeholder.\n"
            "Please set your real Roboflow API key string in your terminal or backend/.env file:\n"
            "   In PowerShell: $env:ROBOFLOW_API_KEY=\"your_real_key_here\"\n"
            "   Or add to backend/.env: ROBOFLOW_API_KEY=your_real_key_here"
        )
        sys.exit(1)

    try:
        from roboflow import Roboflow
    except ImportError:
        logger.error("❌ Roboflow package not installed. Run 'pip install roboflow'")
        sys.exit(1)

    logger.info("Connecting to Roboflow API with secure key...")
    rf = Roboflow(api_key=api_key)

    raw_dir = os.path.join(os.path.dirname(__file__), "datasets", "raw")
    os.makedirs(raw_dir, exist_ok=True)

    ds1_dir = os.path.join(raw_dir, "ds1_injured_animal")
    ds3_dir = os.path.join(raw_dir, "ds3_injured_animal_new")

    # Download Dataset 1
    logger.info("Downloading Dataset 1 (injured-animal-detector)...")
    try:
        project1 = rf.workspace("sunny-83vgc").project("injured-animal-detector-6zzbu")
        dataset1 = project1.version(1).download("yolov8", location=ds1_dir)
        logger.info(f"✅ Dataset 1 downloaded successfully to {ds1_dir}")
    except Exception as e:
        logger.warning(f"Attempting alternative workspace path for Dataset 1: {e}")
        try:
            project1 = rf.workspace("animalwounded").project("injured-animal-detector-6zzbu-oojbn")
            dataset1 = project1.version(1).download("yolov8", location=ds1_dir)
            logger.info(f"✅ Dataset 1 downloaded successfully to {ds1_dir}")
        except Exception as e2:
            logger.error(f"Failed to download Dataset 1: {e2}")

    # Download Dataset 3
    logger.info("Downloading Dataset 3 (injured-animal-detector-new)...")
    try:
        project3 = rf.workspace("personal-use-ffc2w").project("injured-animal-detector-new-fhrcj")
        dataset3 = project3.version(1).download("yolov8", location=ds3_dir)
        logger.info(f"✅ Dataset 3 downloaded successfully to {ds3_dir}")
    except Exception as e:
        logger.warning(f"Attempting alternative workspace path for Dataset 3: {e}")
        try:
            project3 = rf.workspace("imtired").project("injured-animal-detector-new")
            dataset3 = project3.version(1).download("yolov8", location=ds3_dir)
            logger.info(f"✅ Dataset 3 downloaded successfully to {ds3_dir}")
        except Exception as e2:
            logger.error(f"Failed to download Dataset 3: {e2}")

if __name__ == "__main__":
    download_datasets()
