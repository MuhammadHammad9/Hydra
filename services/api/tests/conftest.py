"""Load services/api/app.py under a unique module name (the board also has an app.py)."""

import dataclasses
import importlib.util
import pathlib

import fakeredis
import pytest
from fastapi.testclient import TestClient

APP_PATH = pathlib.Path(__file__).resolve().parents[1] / "app.py"


@pytest.fixture(scope="session")
def _module():
    spec = importlib.util.spec_from_file_location("storm_api_app", APP_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def api(_module, monkeypatch):
    """The app module with a fresh fakeredis and default settings for every test."""
    server = fakeredis.FakeServer()
    fake = fakeredis.FakeStrictRedis(server=server, decode_responses=True)
    monkeypatch.setattr(_module, "r", fake)
    monkeypatch.setattr(_module, "settings", _module.Settings(work_ms=5))
    _module._player_cache.clear()
    _module.redis_server = server
    return _module


@pytest.fixture
def set_settings(api, monkeypatch):
    def apply(**changes):
        monkeypatch.setattr(api, "settings", dataclasses.replace(api.settings, **changes))

    return apply


@pytest.fixture
def client(api):
    with TestClient(api.app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def player(client):
    """A joined player: returns the join response."""
    resp = client.post("/api/join", json={"name": "Ali"})
    assert resp.status_code == 200
    return resp.json()
