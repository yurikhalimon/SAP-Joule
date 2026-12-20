"""Test-level conftest: ensure app/ is on sys.path for all tests in this directory."""
import sys
from pathlib import Path

# Add app/ to sys.path so tool modules can be imported directly
_app_path = str(Path(__file__).parent.parent / "app")
if _app_path not in sys.path:
    sys.path.insert(0, _app_path)
