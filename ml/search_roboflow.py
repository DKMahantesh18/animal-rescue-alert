import requests
import urllib3
import os
import json
from dotenv import load_dotenv

load_dotenv('backend/.env')
api_key = os.getenv('ROBOFLOW_API_KEY')
urllib3.disable_warnings()

queries = [
    'cow classification',
    'buffalo classification',
    'goat classification',
    'sheep classification',
    'horse classification',
    'donkey classification',
    'chicken classification',
    'pig classification',
    'rabbit classification',
    'duck classification'
]

results_map = {}
for q in queries:
    query_param = q.replace(' ', '+')
    r = requests.get(f'https://api.roboflow.com/universe/search?q={query_param}&api_key={api_key}', verify=False)
    if r.status_code == 200:
        data = r.json()
        candidates = []
        for item in data.get('results', []):
            if item.get('latestVersion'):
                workspace_url = item['workspace']['url']
                project_url = item['url'].split('/')[-1]
                candidates.append({
                    'name': item.get('name'),
                    'workspace': workspace_url,
                    'project': project_url,
                    'version': item.get('latestVersion'),
                    'images': item.get('images'),
                    'classes': item.get('classes', []),
                    'type': item.get('type')
                })
        results_map[q] = candidates[:5]
    else:
        results_map[q] = f'Error {r.status_code}'

for q, cands in results_map.items():
    print(f'=== {q.upper()} ===')
    if isinstance(cands, list):
        for c in cands:
            print(f"  workspace: '{c['workspace']}', project: '{c['project']}', v: {c['version']}, type: {c['type']}, imgs: {c['images']}, classes: {c['classes'][:5]}")
    else:
        print(cands)
