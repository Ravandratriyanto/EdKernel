"""Shared setup for tests/ (same idea as Ratsniffer's conftest.py).

1. Put the repo root on the import path, so `import app` and `import core...` work.
2. Point DB_DIR at a throwaway folder BEFORE anything imports users / app /
   sessionlog — they read it at import time. Tests never touch .logs/users.db
   or the real session log.
3. Run from the repo root: app.py opens 'curricula/...' with relative paths.
4. The `live` marker: tests that call real Groq. They are skipped when there is
   no API_KEY, and plain CI never runs them (it passes -m "not live").
"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

os.environ['DB_DIR'] = tempfile.mkdtemp(prefix='edk-tests-')
os.environ.pop('DEV_BYPASS_AUTH', None)   # a test that wants it turns it on itself


def _have_api_key() -> bool:
    if os.environ.get('API_KEY', '').strip():
        return True
    from dotenv import dotenv_values
    return bool((dotenv_values(ROOT / '.env').get('API_KEY') or '').strip())


def pytest_collection_modifyitems(config, items):
    if _have_api_key():
        return
    skip = pytest.mark.skip(reason='live test: needs API_KEY (in the environment or .env)')
    for item in items:
        if 'live' in item.keywords:
            item.add_marker(skip)
