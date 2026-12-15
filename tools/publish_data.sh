#!/usr/bin/env bash
set -euo pipefail

cd ~/projects/up-circle-rate-data

echo "=== 1. Validating all JSON files ==="
python3 - << 'PYCHECK'
import json
from pathlib import Path

for p in sorted(Path(".").rglob("*.json")):
    if ".venv" in p.parts or "work" in p.parts:
        continue
    data = json.loads(p.read_text(encoding="utf-8"))
    count = len(data.get("locations", data.get("districts", [])))
    print(f"  OK  {p} ({p.stat().st_size / 1024:.1f} KB, {count} entries)")
PYCHECK

echo "=== 2. Checking Git changes ==="
git status -s

MSG="${1:-Update UP circle rate data}"
git add up_catalog.json .gitignore tools/ sre/
# Add any newly created district folders (e.g. mzn/, sml/) if tracked or new JSONs exist
find . -maxdepth 2 -name 'sr_*.json' -exec git add {} +

if git diff --cached --quiet; then
  echo "No staged changes to push."
  exit 0
fi

git commit -m "$MSG"
git push origin main
echo "=== Live on GitHub! Phones will auto-sync on next launch or Sync tap. ==="
