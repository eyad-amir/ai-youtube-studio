"""Pytest fixtures providing isolated SQLite database and project storage per test."""
from __future__ import annotations

import sys
import os
import tempfile

_runtime = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
for key in ("DATA", "PROJECTS", "ASSETS"):
    os.environ[f"AIYT_{key}_DIR"] = os.path.join(_runtime.name, key)
os.environ["GOOGLE_CLIENT_ID"] = os.environ["GOOGLE_CLIENT_SECRET"] = ""
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database import Database
from app.migrations.runner import run_migrations


@pytest.fixture()
def test_db(tmp_path: Path) -> Database:
    db = Database(tmp_path / "test_studio.db")
    run_migrations(db)
    db.set_setting("projects_dir", str(tmp_path / "projects"))
    db.set_setting("assets_dir", str(tmp_path / "assets"))
    return db
