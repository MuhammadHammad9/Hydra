"""Load services/board/app.py under a unique module name (the API also has an app.py)."""

import importlib.util
import os
import pathlib
import sys

import fakeredis
import pytest

APP_PATH = pathlib.Path(__file__).resolve().parents[1] / "app.py"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(APP_PATH.parent))  # board_rules.py and board_cluster.py
HOST_KEY = "test-host-key"


@pytest.fixture(scope="session")
def mod():
    os.environ.setdefault("HOST_KEY", HOST_KEY)
    spec = importlib.util.spec_from_file_location("storm_board_app", APP_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def make_board(mod):
    """Factory: a Board with fakeredis, Kubernetes off, and settings overridden by keyword."""

    def factory(**env):
        values = {"HOST_KEY": HOST_KEY, "K8S_MODE": "off"}
        values.update({k: str(v) for k, v in env.items()})
        settings = mod.load_settings(values)
        redis_client = fakeredis.FakeAsyncRedis(
            server=fakeredis.FakeServer(), decode_responses=True
        )
        return mod.Board(settings, redis_client=redis_client)

    return factory
