import os
import sys
import ssl
import urllib3
import requests
from dotenv import load_dotenv

ssl._create_default_https_context = ssl._create_unverified_context
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

original_request = requests.Session.request
def unverified_request(self, method, url, **kwargs):
    kwargs['verify'] = False
    return original_request(self, method, url, **kwargs)
requests.Session.request = unverified_request

load_dotenv('backend/.env')
api_key = os.getenv('ROBOFLOW_API_KEY')
print(f"API key loaded: {bool(api_key)}")

from roboflow import Roboflow
rf = Roboflow(api_key=api_key)

dest = os.path.join("ml", "datasets", "raw", "chicken_duck")
os.makedirs(dest, exist_ok=True)
print("Downloading chicken_duck...")
project = rf.workspace("chickenduck-54c3k").project("chicken-duck-ntaee")
version = project.version(2)
print(f"Version details: {version}")
ds = version.download("folder", location=dest)
print(f"Downloaded to {dest}")
