import requests
import urllib3
import os
import json
from dotenv import load_dotenv

load_dotenv('backend/.env')
api_key = os.getenv('ROBOFLOW_API_KEY')
urllib3.disable_warnings()

queries = [
    'donkey',
    'donkey detection',
    'horse detection',
    'horse',
    'goat',
    'sheep',
    'pig',
    'domestic animals',
    'farm animals'
]

for q in queries:
    query_param = q.replace(' ', '+')
    r = requests.get(f'https://api.roboflow.com/universe/search?q={query_param}&api_key={api_key}', verify=False)
    if r.status_code == 200:
        data = r.json()
        print(f'=== SEARCH: {q.upper()} ===')
        for item in data.get('results', [])[:6]:
            if item.get('latestVersion'):
                w_url = item['workspace']['url']
                p_url = item['url'].split('/')[-1]
                print(f"  name: '{item.get('name')}', workspace: '{w_url}', project: '{p_url}', v: {item.get('latestVersion')}, type: {item.get('type')}, imgs: {item.get('images')}, classes: {item.get('classes', [])[:6]}")
