"""pytest set-up for the V21 tools: put tools/v21 on the import path. Run from the repo root:  python3 -m pytest tests/v21"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "v21"))
