"""Check the deployable model and API without credentials or private test files."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.update(PYTHON_DOTENV_DISABLED='1', SUPABASE_URL='', SUPABASE_SECRET_KEY='',
                  MODEL_BUNDLE_DIR=str(ROOT/'artifacts/model'), MODEL_VERSION='week2-sequence-v1')
from fastapi.testclient import TestClient
from api.main import app

with TestClient(app) as client:
    for route in ('/health', '/metadata', '/evaluation'):
        response = client.get(route)
        assert response.status_code == 200, route
    players = client.get('/players').json()['players']
    payload = {'pitcher_id':next(p['id'] for p in players if p['role']=='pitcher'),
               'batter_id':next(p['id'] for p in players if p['role']=='batter'),
               'state':{'balls':0,'strikes':0,'outs':0,'bases':[False]*3},'sequence':[]}
    assert client.post('/predict', json=payload).status_code == 200
print('Runtime model, metadata, evaluation and prediction checks passed.')
