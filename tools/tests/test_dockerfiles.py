"""Static checks of the image recipes (FR-K-12): a missing COPY only shows as a crash at start."""

import json
from pathlib import Path

import pytest

SERVICES = Path(__file__).resolve().parents[2] / "services"


@pytest.mark.parametrize("service", ["api", "board"])
def test_fr_k_12_image_copies_every_module(service):
    folder = SERVICES / service
    copied = set()
    for line in (folder / "Dockerfile").read_text(encoding="utf-8").splitlines():
        if line.startswith("COPY "):
            copied.update(line.split()[1:-1])
    missing = {p.name for p in folder.glob("*.py")} - copied
    assert not missing, f"services/{service}/Dockerfile does not copy {sorted(missing)}"


@pytest.mark.parametrize("service", ["api", "board"])
def test_d_070_idle_connections_outlive_the_router(service):
    """Traefik reuses idle connections for 90 s; a shorter uvicorn limit means 502 answers."""
    text = (SERVICES / service / "Dockerfile").read_text(encoding="utf-8")
    cmd = json.loads(text[text.index("CMD [") + 4 :])
    assert int(cmd[cmd.index("--timeout-keep-alive") + 1]) > 90
