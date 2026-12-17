"""HTTP API integration tests using FastAPI TestClient."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_api_health_hardware_providers_and_frontend():
    with TestClient(app, base_url="http://127.0.0.1:8765") as client:
        h = client.get("/api/system/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        hw = client.get("/api/system/hardware")
        assert hw.status_code == 200
        assert hw.json()["ffmpeg"]["available"] is True

        prov = client.get("/api/system/providers")
        assert prov.status_code == 200
        assert prov.json()["zero_cost_mode"] is True
        assert len(prov.json()["providers"]) >= 8

        auto_st = client.get("/api/automation/status")
        assert auto_st.status_code == 200
        assert "local_execution_notice" in auto_st.json()

        # Compiled React SPA served at root
        root = client.get("/")
        assert root.status_code == 200
        assert "AI YouTube Studio" in root.text
