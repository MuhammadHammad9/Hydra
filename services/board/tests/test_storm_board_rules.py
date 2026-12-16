"""Rules engine, percentile and settings (TC-B-01 to TC-B-05, FR-G-01 to FR-G-06, FR-G-12)."""

import pytest
from admin_test_data import ADMIN_HASH
from fake_clock import FakeClock, run_ticks

BASE = {"HOST_KEY": "k", "ADMIN_PASSWORD_HASH": ADMIN_HASH}


def test_tc_b_01_percentile_nearest_rank(mod):
    assert mod.percentile([10, 20, 30, 40, 50]) == 50
    assert mod.percentile([50, 10, 40, 20, 30]) == 50  # input order does not matter
    assert mod.percentile([1, 2, 3, 4]) is None  # fewer than 5 samples
    assert mod.percentile([]) is None
    assert mod.percentile(list(range(21))) == 19  # index round(0.95 x 20) = 19


@pytest.mark.parametrize("n, index", [(5, 4), (11, 10), (21, 19), (31, 28), (100, 94)])
def test_tc_b_01_percentile_pins_round_half_even(mod, n, index):
    # round(9.5) is 10 and round(28.5) is 28 in Python; a refactor must not change this (D-039).
    assert mod.percentile(list(range(n))) == index


def _game(mod, **env):
    s = mod.load_settings({**BASE, **{k: str(v) for k, v in env.items()}})
    return mod.Game(s), FakeClock()


def test_tc_b_02_phase_transitions(mod):
    game, clock = _game(mod)
    assert game.phase(clock.now) == "lobby" and game.time_left(clock.now) is None
    game.start_round(clock.now, 1)
    assert (game.phase(clock.now), game.round) == ("warmup", 1)
    run_ticks(game, clock, 44.5, None)
    assert game.phase(clock.now) == "warmup"
    run_ticks(game, clock, 0.5, None)
    assert game.phase(clock.now) == "battle"  # exactly 45 s
    run_ticks(game, clock, 105, None)
    assert (game.phase(clock.now), game.winner) == ("over", "cloud")
    assert game.time_left(clock.now) == 0.0


def test_tc_b_02_custom_constants_are_honoured(mod):
    game, clock = _game(mod, ROUND_SECONDS=60, GRACE_SECONDS=10, BREACH_SECONDS=5)
    game.start_round(clock.now, 1)
    assert game.time_left(clock.now) == 60
    run_ticks(game, clock, 10, None)
    assert game.phase(clock.now) == "battle"
    run_ticks(game, clock, 50, None)
    assert game.winner == "cloud" and clock.now - game.start == 60


def test_tc_b_03_breach_resets(mod):
    game, clock = _game(mod, GRACE_SECONDS=0)
    game.start_round(clock.now, 1)
    run_ticks(game, clock, 10, 600)
    assert game.breach_seconds(clock.now) == pytest.approx(9.75, abs=0.3)
    run_ticks(game, clock, 0.25, 400)  # one sample below the threshold
    assert game.breach_since is None and game.breach_seconds(clock.now) == 0.0
    run_ticks(game, clock, 5, 600)
    assert game.breach_seconds(clock.now) < 5.1  # restarted from zero, not 15
    run_ticks(game, clock, 0.25, None)  # undefined p95 also resets
    assert game.breach_since is None and game.winner is None


def test_tc_b_03_breach_does_not_count_in_warmup(mod):
    game, clock = _game(mod)
    game.start_round(clock.now, 1)
    run_ticks(game, clock, 44.75, 900)  # all of warmup at 900 ms
    assert game.breach_since is None and game.winner is None
    run_ticks(game, clock, 0.5, 900)  # first ticks of battle start the counter from zero
    assert game.breach_since is not None and game.breach_seconds(clock.now) < 1


def test_tc_b_04_players_win(mod):
    game, clock = _game(mod)
    game.start_round(clock.now, 1)
    run_ticks(game, clock, 150, lambda t: 600 if t >= 50 else 100)
    assert game.winner == "players" and game.phase(clock.now) == "over"
    assert clock.now - game.start == pytest.approx(70.0, abs=0.01)  # 50 s plus 20 s
    assert game.breach_seconds(clock.now) == 20.0 and game.max_breach >= 19.75


def test_tc_b_05_cloud_wins_without_breach(mod):
    game, clock = _game(mod)
    game.start_round(clock.now, 1)
    run_ticks(game, clock, 200, 300)
    assert game.winner == "cloud" and clock.now - game.start == pytest.approx(150, abs=0.01)


def test_tc_b_05_players_win_when_both_end_on_one_tick(mod):
    game, clock = _game(mod, ROUND_SECONDS=100, GRACE_SECONDS=0, BREACH_SECONDS=20)
    game.start_round(clock.now, 1)
    run_ticks(game, clock, 79.75, 100)
    run_ticks(game, clock, 20.25, 600)  # breach completes on the very tick the clock runs out
    assert game.winner == "players"


def test_frozen_leaders_copy_taken_at_over(mod):
    game, clock = _game(mod, ROUND_SECONDS=5, GRACE_SECONDS=0)
    leaders = [{"name": "A", "score": 3}]
    game.start_round(clock.now, 1)
    run_ticks(game, clock, 6, None, leaders=leaders)
    leaders.append({"name": "B", "score": 9})
    assert game.frozen_leaders == [{"name": "A", "score": 3}]


def test_fr_g_11_peaks_and_history(mod):
    game, clock = _game(mod, ROUND_SECONDS=10, GRACE_SECONDS=0)
    game.start_round(clock.now, 1)
    run_ticks(game, clock, 3, 120, rps=40.0, ready_pods=6)
    run_ticks(game, clock, 3, 120, rps=10.0, ready_pods=3)
    assert (game.peak_pods, game.peak_rps) == (6, 40.0)
    seconds = [pair[0] for pair in game.history]
    assert seconds == sorted(set(seconds)) and len(seconds) <= 7  # one pair per second


def test_fr_g_12_settings_from_environment(mod):
    s = mod.load_settings(BASE)
    assert (s.round_seconds, s.grace_seconds, s.breach_seconds, s.threshold_ms) == (
        150,
        45,
        20,
        500,
    )
    s = mod.load_settings({**BASE, "ROUND_SECONDS": "90", "K8S_MODE": "off"})
    assert s.round_seconds == 90 and s.k8s_mode is False


@pytest.mark.parametrize(
    "env",
    [
        {"ROUND_SECONDS": "x"},
        {"BREACH_SECONDS": "0"},
        {"K8S_MODE": "maybe"},
        {"HOST_KEY": ""},
        {"ADMIN_PASSWORD_HASH": ""},
        {"ADMIN_PASSWORD_HASH": "plain-text-password"},
        {"ADMIN_PASSWORD_HASH": "pbkdf2_sha256$1000$c2FsdHNhbHRzYWx0c2FsdA$" + "A" * 43},
    ],
)
def test_fr_g_12_invalid_settings_raise(mod, env):
    with pytest.raises(ValueError):
        mod.load_settings({**BASE, **env})


def test_d_056_missing_secrets_raise(mod):
    with pytest.raises(ValueError, match="HOST_KEY"):
        mod.load_settings({})
    with pytest.raises(ValueError, match="ADMIN_PASSWORD_HASH"):
        mod.load_settings({"HOST_KEY": "k"})


def test_breach_bar_stays_frozen_after_the_cloud_wins_mid_breach(mod):
    game, clock = _game(mod, ROUND_SECONDS=100, GRACE_SECONDS=0, BREACH_SECONDS=20)
    game.start_round(clock.now, 1)
    run_ticks(game, clock, 90, 100)
    run_ticks(game, clock, 10, 600)  # breach is 10 s old when the clock ends the round
    assert game.winner == "cloud"
    at_end = game.breach_seconds(clock.now)
    assert game.breach_seconds(clock.now + 10) == at_end < 20  # does not keep climbing in OVER
