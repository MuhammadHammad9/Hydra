"""Static checks of the image recipes (FR-K-12): a missing COPY only shows as a crash at start."""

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
