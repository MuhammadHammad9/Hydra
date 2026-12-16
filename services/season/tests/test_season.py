"""Tests for the season Lambda (D-060). S3 is moto; no network."""

import json

import boto3
import pytest
from moto import mock_aws

import season

BUCKET = "test-results"


def result(round_id=1, winner="players", leaders=None, pods=4, rps=12.5, breach=20.0):
    return {
        "schema_version": 1,
        "round": round_id,
        "winner": winner,
        "started_at": 1000.0,
        "ended_at": 1150.0,
        "duration_s": 150.0,
        "peak_ready_pods": pods,
        "peak_requests_per_second": rps,
        "players": 3,
        "humans": 2,
        "bots": 1,
        "max_breach_seconds": breach,
        "leaderboard": leaders
        if leaders is not None
        else [
            {"name": "Ali", "color": "#fff", "bot": False, "score": 300},
            {"name": "BOT-T-01", "color": "#fff", "bot": True, "score": 250},
            {"name": "Sara", "color": "#fff", "bot": False, "score": 100},
        ],
        "p95_ms_over_time": [],
        "settings": {},
    }


def event(*keys, bucket=BUCKET):
    return {"Records": [{"s3": {"bucket": {"name": bucket}, "object": {"key": k}}} for k in keys]}


@pytest.fixture
def s3():
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        yield client


def put(s3, key, body):
    s3.put_object(Bucket=BUCKET, Key=key, Body=json.dumps(body).encode())


def read_season(s3):
    return json.loads(s3.get_object(Bucket=BUCKET, Key="season/season.json")["Body"].read())


def test_d060_first_round_creates_season(s3):
    put(s3, "results/round-1-1150.json", result())
    out = season.process(event("results/round-1-1150.json"), s3, now=2000.0)
    assert out == {"counted": 1, "skipped": 0}
    s = read_season(s3)
    assert s["rounds"] == 1
    assert s["wins"] == {"players": 1, "cloud": 0}
    assert s["records"]["peak_ready_pods"] == {"value": 4, "round": 1}
    assert s["top_scores"][0] == {"name": "Ali", "bot": False, "score": 300, "round": 1}
    assert s["most_wins"] == [{"name": "Ali", "bot": False, "wins": 1}]
    assert s["recent"][0]["mvp"] == "Ali"
    assert s["updated_at"] == 2000.0


def test_d060_rounds_accumulate_and_keep_best(s3):
    put(s3, "results/round-1-1150.json", result())
    lb = [{"name": "Ali", "bot": False, "score": 50}, {"name": "Sara", "bot": False, "score": 400}]
    put(s3, "results/round-2-1400.json", result(2, "cloud", lb, pods=10, rps=30.0, breach=5.0))
    season.process(event("results/round-1-1150.json"), s3)
    season.process(event("results/round-2-1400.json"), s3)
    s = read_season(s3)
    assert s["rounds"] == 2
    assert s["wins"] == {"players": 1, "cloud": 1}
    assert s["records"]["peak_ready_pods"] == {"value": 10, "round": 2}
    assert s["records"]["longest_breach_seconds"] == {"value": 20.0, "round": 1}
    assert [(r["name"], r["score"]) for r in s["top_scores"]] == [
        ("Sara", 400),
        ("Ali", 300),
        ("BOT-T-01", 250),
    ]
    assert s["most_wins"] == [{"name": "Ali", "bot": False, "wins": 1}]  # cloud won round 2
    assert [r["round"] for r in s["recent"]] == [2, 1]


def test_d060_repeated_event_counted_once(s3):
    put(s3, "results/round-1-1150.json", result())
    season.process(event("results/round-1-1150.json"), s3)
    out = season.process(event("results/round-1-1150.json"), s3)
    assert out == {"counted": 0, "skipped": 1}
    assert read_season(s3)["rounds"] == 1


def test_d060_other_keys_ignored(s3):
    out = season.process(event("season/season.json", "results/notes.txt", "other/x.json"), s3)
    assert out == {"counted": 0, "skipped": 0}


def test_d060_bad_file_skipped_not_raised(s3):
    s3.put_object(Bucket=BUCKET, Key="results/round-9-1.json", Body=b"{not json")
    put(s3, "results/round-8-1.json", {"schema_version": 1, "winner": None})
    out = season.process(event("results/round-9-1.json", "results/round-8-1.json"), s3)
    assert out == {"counted": 0, "skipped": 2}


def test_d060_url_encoded_key(s3):
    put(s3, "results/round-1 a.json", result())
    out = season.process(event("results/round-1+a.json"), s3)
    assert out["counted"] == 1


def test_d060_bots_stay_labeled_and_names_cleaned():
    s = season.empty_season()
    lb = [{"name": "BOT-X-01\n\x1b[31m" + "x" * 80, "bot": True, "score": 9}]
    season.apply_round(s, result(leaders=lb), "results/round-1-1.json", 0.0)
    row = s["top_scores"][0]
    assert row["bot"] is True
    assert "\n" not in row["name"] and "\x1b" not in row["name"]
    assert len(row["name"]) <= season.NAME_MAX


def test_d060_lists_are_bounded():
    s = season.empty_season()
    for i in range(season.SEEN + 5):
        lb = [{"name": f"P{i}", "bot": False, "score": i}]
        season.apply_round(s, result(i, leaders=lb), f"results/round-{i}-1.json", 0.0)
    assert len(s["recent"]) == season.RECENT
    assert len(s["top_scores"]) == season.TOP
    assert len(s["processed_keys"]) == 2 * season.SEEN
    assert s["rounds"] == season.SEEN + 5


def test_d060_no_player_ids_logged(s3, caplog):
    put(s3, "results/round-1-1150.json", result())
    with caplog.at_level("INFO"):
        season.process(event("results/round-1-1150.json"), s3)
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("season:")]
    assert len(lines) == 1
    assert not any("Ali" in line for line in lines)


def test_d060_second_save_of_same_round_counted_once(s3):
    put(s3, "results/round-1-1150.json", result())
    put(s3, "results/round-1-1155.json", result())
    season.process(event("results/round-1-1150.json"), s3)
    out = season.process(event("results/round-1-1155.json"), s3)
    assert out == {"counted": 0, "skipped": 1}
    assert read_season(s3)["rounds"] == 1


def test_d060_human_beats_bot_for_mvp():
    s = season.empty_season()
    lb = [
        {"name": "BOT-T-01", "bot": True, "score": 900},
        {"name": "Ali", "bot": False, "score": 5},
    ]
    season.apply_round(s, result(leaders=lb), "results/round-1-1.json", 0.0)
    assert s["recent"][0]["mvp"] == "Ali"
    assert s["most_wins"] == [{"name": "Ali", "bot": False, "wins": 1}]
    s2 = season.empty_season()
    bots = [{"name": "BOT-T-01", "bot": True, "score": 9}]
    season.apply_round(s2, result(leaders=bots), "results/round-1-1.json", 0.0)
    assert s2["recent"][0]["mvp"] == "BOT-T-01"


def test_d060_wins_tally_kept_beyond_top_ten():
    s = season.empty_season()
    for i in range(12):
        lb = [{"name": f"P{i:02}", "bot": False, "score": 1}]
        season.apply_round(s, result(i, leaders=lb), f"results/round-{i}-1.json", 0.0)
    lb = [{"name": "P11", "bot": False, "score": 1}]
    season.apply_round(s, result(99, leaders=lb), "results/round-99-1.json", 0.0)
    assert s["most_wins"][0] == {"name": "P11", "bot": False, "wins": 2}
    assert len(s["most_wins"]) == 12


def test_d060_odd_values_and_empty_board():
    s = season.empty_season()
    odd = result(leaders=[], pods=float("nan"), rps="fast", breach=float("inf"))
    odd["leaderboard"] = []
    assert season.apply_round(s, odd, "results/round-1-1.json", 0.0)
    assert s["records"]["peak_ready_pods"]["value"] == 0
    assert s["records"]["peak_requests_per_second"]["value"] == 0.0
    assert s["records"]["longest_breach_seconds"]["value"] == 0.0
    assert s["recent"][0]["mvp"] is None and s["most_wins"] == []
    lb = [{"name": "Ali", "bot": False, "score": "12"}]
    season.apply_round(s, result(2, leaders=lb), "results/round-2-1.json", 0.0)
    assert s["top_scores"][0]["score"] == 12


def test_d060_non_object_and_large_files_skipped(s3):
    s3.put_object(Bucket=BUCKET, Key="results/round-1-1.json", Body=b"[1, 2]")
    s3.put_object(
        Bucket=BUCKET, Key="results/round-2-1.json", Body=b" " * (season.MAX_ROUND_BYTES + 1)
    )
    out = season.process(event("results/round-1-1.json", "results/round-2-1.json"), s3)
    assert out == {"counted": 0, "skipped": 2}


def test_d060_deleted_round_file_skipped(s3):
    out = season.process(event("results/round-1-1.json"), s3)
    assert out == {"counted": 0, "skipped": 1}


def test_d060_older_season_shape_is_merged(s3):
    old = {"schema_version": 1, "rounds": 4, "wins": {"players": 3},
           "top_scores": [{"name": "Old"}, {"name": "Zed", "bot": False, "score": 50}],
           "records": {"peak_ready_pods": {"value": 7, "round": 2}}}  # fmt: skip
    put(s3, "season/season.json", old)
    put(s3, "results/round-5-1.json", result(5))
    season.process(event("results/round-5-1.json"), s3)
    s = read_season(s3)
    assert s["rounds"] == 5
    assert s["wins"] == {"players": 4, "cloud": 0}
    assert s["records"]["peak_ready_pods"] == {"value": 7, "round": 2}
    assert [r["name"] for r in s["top_scores"]] == ["Ali", "BOT-T-01", "Sara", "Zed"]


def test_d060_corrupt_season_kept_and_restarted(s3):
    s3.put_object(Bucket=BUCKET, Key="season/season.json", Body=b"{broken")
    put(s3, "results/round-1-1.json", result())
    out = season.process(event("results/round-1-1.json"), s3, now=5000.0)
    assert out["counted"] == 1
    assert read_season(s3)["rounds"] == 1
    kept = s3.get_object(Bucket=BUCKET, Key="season/corrupt-5000.json")["Body"].read()
    assert kept == b"{broken"
