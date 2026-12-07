import os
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
from roboflow import Roboflow

rf = Roboflow(api_key=os.getenv('ROBOFLOW_API_KEY'))

workspaces_projects = [
    ("puja-qtyyb", "livestock_animals", 1),
    ("ng-wei-xiang", "buffalo-dataset", 1),
    ("capstone-n2tps", "animals-almfn", 1),
    ("capstone-n2tps", "animals-almfn", 2),
    ("restriction", "animals-bjyjh", 1),
]

for w, p, v in workspaces_projects:
    print(f"\nTesting {w}/{p} version {v}...")
    try:
        proj = rf.workspace(w).project(p)
        ver = proj.version(v)
        print(f"  SUCCESS: name={ver.name}, type={ver.type}, exports={ver.exports}, splits={ver.splits}")
    except Exception as e:
        print(f"  ERROR: {e}")
