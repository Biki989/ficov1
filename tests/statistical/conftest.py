"""Path setup for statistical simulation tests (imports the API app)."""
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[2] / "services" / "api"
sys.path.insert(0, str(API_DIR))
