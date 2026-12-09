"""Create the minimal, reproducible source tree used by the AWS Lambda build."""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "lambda_src"

if TARGET.exists():
    shutil.rmtree(TARGET)
(TARGET / "app").mkdir(parents=True)
(TARGET / "datasets").mkdir(parents=True)

for source in (ROOT / "app").glob("*.py"):
    shutil.copy2(source, TARGET / "app" / source.name)
for name in ("knowledge_registry.jsonl", "crisis_resources.json"):
    shutil.copy2(ROOT / "datasets" / name, TARGET / "datasets" / name)
shutil.copy2(ROOT / "app" / "persona_model.json", TARGET / "app" / "persona_model.json")
shutil.copy2(ROOT / "app" / "safety_model.json", TARGET / "app" / "safety_model.json")
shutil.copy2(ROOT / "requirements.txt", TARGET / "requirements.txt")
print(f"Prepared Lambda source: {TARGET}")
print(f"Python modules: {len(list((TARGET / 'app').glob('*.py')))}")
print(f"Runtime data files: {len(list((TARGET / 'datasets').iterdir()))}")
