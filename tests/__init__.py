"""Offline checks. Run: python -m unittest discover -s tests -t . (needs the PostgreSQL container)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
