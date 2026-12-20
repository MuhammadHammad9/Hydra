"""Tests of the tuning runner (T-060): run kinds and the RESULT line."""

import importlib.util
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("tune_run", TOOLS / "tune_run.py")
tune = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tune)


def test_t_060_run_kinds_follow_the_protocol():
    a, b, d = (tune.commands(k, "http://x", "t1") for k in "ABD")
    assert "--power" not in a[0] and "--power" in b[0]
    assert a[0][a[0].index("--bots") + 1] == b[0][b[0].index("--bots") + 1] == "5"
    assert len(d) == 2 and d[1][d[1].index("--at") + 1] == "70"
    with pytest.raises(ValueError):
        tune.commands("Z", "http://x", "t1")


def test_t_060_result_line_measures_the_round():
    samples = [
        (1, "warmup", None, 0.0, 2),
        (46, "battle", 800, 0.1, 2),
        (61, "battle", 620, 0.8, 6),
        (70, "over", 200, 1.0, 6),
    ]
    line = tune.summary(3, "B", samples, 150, "players")
    assert "run=3 kind=B winner=players peak_pods=6 max_battle_p95=800" in line
    assert "first_scaleup_s=61 p95_at_60s=620 max_breach=1.0 battle_start_s=46 end_s=70" in line
