"""Tests for tools/flash_sim.py (T-048, D-064 draft). The simulator is a model [M]; these
tests pin its rules (D-035, D-039, D-061), its parsing of the real evidence and determinism."""

import dataclasses
import importlib.util
import json
import pathlib
import random
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses resolve string annotations through sys.modules
    spec.loader.exec_module(mod)
    return mod


sim = load("flash_sim", ROOT / "tools" / "flash_sim.py")
rules = load("board_rules_for_sim", ROOT / "services" / "board" / "board_rules.py")
TUNE_LOG = ROOT / "evidence" / "T-060-tune-set1.log"


# --------------------------------------------------------------------------- p95 rule
def test_percentile_matches_board_rules():
    rng = random.Random(4)
    for n in list(range(0, 40)) + [100, 401]:
        values = [rng.uniform(1, 2000) for _ in range(n)]
        assert sim.percentile(values) == rules.percentile(values), n


@pytest.mark.parametrize("n", [5, 11, 21, 31])
def test_percentile_nearest_rank_pins(n):
    values = list(range(1, n + 1))
    assert sim.percentile(values) == values[round(0.95 * (n - 1))]
    assert sim.percentile(values[:4]) is None


def test_battle_only_window_ignores_warmup_samples():
    # Load only during warm-up (saturated, slow taps), none in BATTLE. With D-061 the battle
    # window is empty, so p95 is undefined at once; the old rule still sees warm-up taps for
    # up to 10 s.
    p = sim.Params(load_duration=40.0, pod_ready_delay=500, metrics_lag=500, stop_on_win=False)
    new = sim.simulate(p)
    old = sim.simulate(dataclasses.replace(p, battle_only=False))
    t = p.grace_seconds + 1
    assert new.at(t)["phase"] == "battle" and new.at(t)["p95"] is None
    assert old.at(t)["p95"] is not None and old.at(t)["p95"] >= p.threshold_ms
    assert new.max_battle_p95 is None and old.max_battle_p95 is not None
    assert all(r["breach"] == 0.0 for r in new.rows)


def test_players_win_after_breach_seconds_and_never_in_warmup():
    p = sim.Params(pod_ready_delay=500, metrics_lag=500)  # the cloud never scales
    res = sim.simulate(p)
    assert res.winner == "players"
    assert p.grace_seconds + p.breach_seconds <= res.winner_at <= p.grace_seconds + 22
    assert all(r["breach"] == 0.0 for r in res.rows if r["phase"] == "warmup")


def test_idle_round_is_a_cloud_win_with_no_p95():
    res = sim.simulate(sim.Params(bots=0))
    assert res.winner == "cloud" and res.max_battle_p95 is None
    assert res.peak_ready == 2


# --------------------------------------------------------------------------- HPA and nodes
def test_hpa_respects_d035_limits():
    p = sim.Params(bots=40, max_pods=30, nodes=10, stop_on_win=False)
    res = sim.simulate(p)
    rows = res.rows
    step = int(p.hpa_period / p.dt)
    for i in range(step, len(rows)):
        before, now = rows[i - step]["desired"], rows[i]["desired"]
        assert now - before <= max(before, p.up_pods), (rows[i]["t"], before, now)
    assert max(r["desired"] for r in rows) <= p.max_pods
    assert min(r["desired"] for r in rows) >= p.min_pods


def test_hpa_scale_down_waits_and_removes_two_per_period():
    # 10 pods, load stops at 40 s: nothing is removed until the lagged metric shows the drop
    # and the 60 s stabilisation window has passed, then at most 2 pods per 15 s, down to 2.
    p = sim.Params(load_duration=38.0, start_pods=10, round_seconds=400, stop_on_win=False)
    res = sim.simulate(p)
    desired = [(r["t"], r["desired"]) for r in res.rows]
    assert all(d == 10 for t, d in desired if t < 40 + p.metrics_lag + p.down_window)
    step = int(p.hpa_period / p.dt)
    for i in range(step, len(desired)):
        assert desired[i - step][1] - desired[i][1] <= p.down_pods
    assert desired[-1][1] == p.min_pods


def test_first_scale_up_from_saturation_is_two_to_six():
    res = sim.simulate(sim.Params(stop_on_win=False))
    ups = sorted({r["ready"] for r in res.rows})
    assert ups[:2] == [2, 6]  # 100 % or 4 pods per 15 s: max(2, 4) more pods


def test_pods_beyond_node_capacity_are_pending_until_a_node_arrives():
    p = sim.Params(bots=60, max_pods=20, round_seconds=600, stop_on_win=False, load_duration=600)
    res = sim.simulate(p)
    slots2 = int((2 * p.node_alloc - p.system_requests) // p.pod_request)
    assert res.peak_pending > 0
    for r in res.rows:
        if r["nodes"] == 2:
            assert r["desired"] - r["pending"] <= slots2
            assert r["ready"] <= slots2
    assert res.first_node_s is not None and res.peak_nodes > 2
    first_pending = next(r["t"] for r in res.rows if r["pending"] > 0)
    gone = next(r for r in res.rows if r["t"] > res.first_node_s and r["pending"] == 0)
    assert first_pending < res.first_node_s <= gone["t"]


def test_node_boot_delay_and_asg_max():
    p = sim.Params(bots=60, max_pods=30, round_seconds=900, stop_on_win=False, load_duration=900)
    res = sim.simulate(p)
    assert res.first_node_s >= p.tt_datapoints * 60 + p.node_boot_s
    assert res.peak_nodes <= 1 + p.asg_max_workers


# --------------------------------------------------------------------------- strategies
def test_prewarm_beats_reactive_on_time_to_capacity():
    for scenario in ("A", "B"):
        rows = dict(sim.compare(sim.Params(stop_on_win=False), scenario))
        assert rows["prewarm"].time_to_capacity_s < rows["reactive"].time_to_capacity_s
        # extra pods on the nodes already paid for cost nothing more; prewarmed nodes do
        assert rows["prewarm"].cost >= rows["reactive"].cost


def test_step_policy_adds_a_node_sooner_than_target_tracking_in_the_finale():
    rows = dict(sim.compare(sim.Params(), "finale"))
    assert rows["step"].first_node_s < rows["reactive"].first_node_s
    assert rows["prewarm"].peak_pending <= rows["reactive"].peak_pending


def test_cost_uses_d061_rates():
    p = sim.Params(bots=0)
    res = sim.simulate(p)
    assert res.cost == pytest.approx(p.cost_per_hour * (p.round_seconds + p.dt) / 3600, rel=1e-6)
    pre = sim.simulate(dataclasses.replace(p, strategy="prewarm", prewarm_nodes=1))
    extra = p.node_cost_per_hour * (p.prewarm_lead + p.round_seconds + p.dt) / 3600
    assert pre.cost == pytest.approx(res.cost + extra, rel=1e-6)


def test_unknown_strategy_is_refused():
    with pytest.raises(ValueError):
        sim.simulate(sim.Params(strategy="magic"))


# --------------------------------------------------------------------------- calibration
def test_calibrate_parses_the_real_tuning_log():
    runs = sim.parse_tuning_log(TUNE_LOG.read_text(encoding="utf-8"), "set1")
    assert [r.kind for r in runs] == ["A", "A", "A", "B", "B", "B", "B"]
    assert [r.start_pods for r in runs] == [2, 10, 10, 10, 10, 2, 2]
    assert [r.winner for r in runs] == ["cloud"] * 6 + ["players"]
    assert runs[0].first_scaleup_s == 66 and runs[0].p95_at_60s == 501
    assert runs[0].samples[0] == (1.0, "warmup", None, 2)
    assert runs[6].end_s == 68
    kept, skipped = sim.fair_runs(runs, sim.Params())
    assert [r.name for r in kept] == ["set1#run1", "set1#run7"]
    assert len(skipped) == 5  # 4 started with 10 pods, run 6 had an unknown light load


def test_calibrate_fits_and_improves_on_the_prd_guesses():
    runs = sim.parse_tuning_log(TUNE_LOG.read_text(encoding="utf-8"), "set1")
    kept, _ = sim.fair_runs(runs, sim.Params())
    fit = sim.calibrate(kept, quick=True)
    assert fit["score_after"] <= fit["score_before"]
    assert 10 <= fit["pod_ready_delay"] + fit["metrics_lag"] <= 90
    assert len(fit["errors"]) == 2


def test_calibrate_reads_round_json_with_and_without_timeline(tmp_path):
    obj = {
        "schema_version": 1,
        "winner": "cloud",
        "duration_s": 150.0,
        "peak_ready_pods": 6,
        "players": 5,
        "humans": 0,
        "bots": 5,
        "p95_ms_over_time": [[0.0, None], [5.0, 800], [50.0, 700], [70.0, 150]],
        "settings": {"grace_seconds": 45, "work_ms": 50},
    }
    path = tmp_path / "round-1-1.json"
    path.write_text(json.dumps(obj), encoding="utf-8")
    (run,) = sim.load_observed(str(path))
    assert run.kind == "J" and run.bots == 5 and run.start_pods is None
    assert run.samples[2] == (50.0, "battle", 700.0, None)
    obj["scaling_timeline"] = [[0, 2, 2, 2], [5, 2, 2, 2], [50, 2, 6, 2], [70, 6, 6, 2]]
    path.write_text(json.dumps(obj), encoding="utf-8")
    (run,) = sim.load_observed(str(path))
    assert run.start_pods == 2 and run.samples[3][3] == 6
    res = sim.simulate(sim.params_for(run, sim.Params()))
    assert sim.fit_error(run, res)["pods_rms"] >= 0


def test_cli_calibrate_on_the_real_log(capsys):
    assert sim.main(["calibrate", "--quick", str(TUNE_LOG)]) == 0
    out = capsys.readouterr().out
    assert "[M]" in out and "fitted pod_ready_delay=" in out and "skip set1" not in out
    assert "T-060-tune-set1#run1" in out


# --------------------------------------------------------------------------- what-if
def test_whatif_changes_only_one_knob():
    base = sim.Params()
    rows = sim.whatif(base, "work_ms", [35, 70], trials=2)
    assert [r["value"] for r in rows] == [35, 70]
    for r in rows:
        diff = [
            f.name
            for f in dataclasses.fields(sim.Params)
            if f.name not in ("bots", "rate", "humans", "power", "power_times")
            and getattr(r["a"].params, f.name) != getattr(base, f.name)
        ]
        assert diff == ["work_ms"]
        assert r["a"].params.power is False and r["b"].params.power is True
        assert 0.0 <= r["p_rule"] <= 1.0
    with pytest.raises(ValueError):
        sim.whatif(base, "colour")


def test_cli_whatif_prints_model_labelled_recommendation(capsys):
    assert (
        sim.main(["whatif", "--knob", "breach_seconds", "--values", "15,25", "--trials", "2"]) == 0
    )
    out = capsys.readouterr().out
    assert "Recommendation [M] model output, not a measurement" in out
    assert "breach_seconds" in out


def test_cli_run_and_compare(capsys):
    assert sim.main(["run", "--bots", "3", "--trace"]) == 0
    assert sim.main(["compare", "--scenario", "A"]) == 0
    out = capsys.readouterr().out
    assert out.count("[M]") >= 2 and "prewarm" in out and "cost" in out


# --------------------------------------------------------------------------- determinism
def test_everything_is_deterministic():
    p = sim.Params(power=True, noise=0.1, randomize=True, seed=7)
    a, b = sim.simulate(p), sim.simulate(p)
    assert a.rows == b.rows and a.summary() == b.summary()
    assert sim.outcome_probs(sim.Params(), 3) == sim.outcome_probs(sim.Params(), 3)
    c = sim.simulate(dataclasses.replace(p, seed=8))
    assert c.rows != a.rows  # the seed matters when there is randomness
