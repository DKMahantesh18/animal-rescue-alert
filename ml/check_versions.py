import os
import requests
import json
from dotenv import load_dotenv

load_dotenv('backend/.env')
api_key = os.getenv('ROBOFLOW_API_KEY')

workspaces_projects = [
    ("puja-qtyyb", "livestock_animals"),
    ("ng-wei-xiang", "buffalo-dataset"),
    ("capstone-n2tps", "animals-almfn"),
    ("restriction", "animals-bjyjh"),
]

for w, p in workspaces_projects:
    print(f"\n==================== {w}/{p} ====================")
    r = requests.get(f"https://api.roboflow.com/{w}/{p}?api_key={api_key}", verify=False)
    if r.status_code == 200:
        data = r.json().get("project", {})
        print("Images:", data.get("images"))
        print("Versions count:", data.get("versions"))
        
        # Check versions list endpoint
        vr = requests.get(f"https://api.roboflow.com/{w}/{p}/versions?api_key={api_key}", verify=False)
        if vr.status_code == 200:
            v_data = vr.json()
            print("Versions endpoint data:")
            for v in v_data.get("versions", []):
                print(f"  v{v.get('version')} (id: {v.get('id')}) | images: {v.get('images')} | exports: {v.get('exports')}")
        else:
            print("Versions endpoint status:", vr.status_code, vr.text[:150])
    else:
        print("Error:", r.status_code, r.text[:150])
