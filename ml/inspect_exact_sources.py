import os
import sys
import ssl
import urllib3
import requests
import json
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

target_sources = [
    {
        "id": "ds1",
        "name": "Livestock Animals",
        "url": "https://universe.roboflow.com/puja-qtyyb/livestock_animals",
        "workspace": "puja-qtyyb",
        "project": "livestock_animals"
    },
    {
        "id": "ds2",
        "name": "Buffalo Dataset",
        "url": "https://universe.roboflow.com/ng-wei-xiang/buffalo-dataset",
        "workspace": "ng-wei-xiang",
        "project": "buffalo-dataset"
    },
    {
        "id": "ds3",
        "name": "Animals Dataset",
        "url": "https://universe.roboflow.com/capstone-n2tps/animals-almfn",
        "workspace": "capstone-n2tps",
        "project": "animals-almfn"
    },
    {
        "id": "ds4",
        "name": "Animals Dataset — 36 Classes",
        "url": "https://universe.roboflow.com/restriction/animals-bjyjh",
        "workspace": "restriction",
        "project": "animals-bjyjh"
    }
]

inspection_results = []

for src in target_sources:
    w = src["workspace"]
    p = src["project"]
    # Check project metadata via Roboflow API
    api_url = f"https://api.roboflow.com/{w}/{p}?api_key={api_key}"
    resp = requests.get(api_url, verify=False)
    status_code = resp.status_code
    
    info = {
        "source": src,
        "status_code": status_code,
        "accessible": status_code == 200,
        "error": None,
        "project_type": None,
        "license": None,
        "versions": [],
        "classes": [],
        "images_count": 0
    }
    
    if status_code == 200:
        data = resp.json()
        project_data = data.get("project", {})
        info["project_type"] = project_data.get("type")
        info["license"] = project_data.get("license")
        info["images_count"] = project_data.get("images")
        info["classes"] = project_data.get("classes", {})
        
        version_list = []
        versions = project_data.get("versions")
        if isinstance(versions, list):
            for v in versions:
                version_list.append({
                    "version": v.get("version"),
                    "name": v.get("name"),
                    "images": v.get("images"),
                    "splits": v.get("splits"),
                    "exports": v.get("exports")
                })
        else:
            info["version_count"] = versions
        info["versions"] = version_list
        info["raw_keys"] = list(project_data.keys())
    else:
        info["error"] = resp.text[:200]
        
    inspection_results.append(info)

print(json.dumps(inspection_results, indent=2))
