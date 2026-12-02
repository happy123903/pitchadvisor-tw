"""Evaluate, never train or calibrate, the fixed model model on 2025."""
from pathlib import Path
import sys
import shutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.final_evaluation import run

if __name__ == '__main__':
    run(ROOT, ROOT / 'local-only/reports/evaluation')
    public = ROOT / 'artifacts/public'
    public.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'local-only/reports/evaluation/final_evaluation_public.json', public / 'final_evaluation_public.json')
