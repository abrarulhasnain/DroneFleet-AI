"""Ensure the backend directory is importable when running pytest from backend/.

Pytest 9 removed the ``pythonpath`` ini option, so this small conftest inserts
the backend root (this file's directory) into sys.path so the test suite can be
run with the documented ``py -m pytest -q`` command. This file is additive and
does not change any test behavior.
"""
import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))
