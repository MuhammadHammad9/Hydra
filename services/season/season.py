"""Season leaderboard: an AWS Lambda function run by S3 when the board saves a round (D-060).

Trigger: s3:ObjectCreated:* on keys `results/round-*.json` in the results bucket.
Effect: reads the round file and updates `season/season.json` in the same bucket.

Only the standard library and boto3 (part of the Lambda Python runtime) are used,
so the deployment package is this one file. Logs one line per round, never player ids.
"""

from __future__ import annotations

import json
import logging
import os
import time
import urllib.parse

log = logging.getLogger()
log.setLevel(logging.INFO)

SEASON_KEY = os.environ.get("SEASON_KEY", "season/season.json")
RESULT_PREFIX = "results/round-"
MAX_ROUND_BYTES = 1_000_000  # a round file is a few KB; refuse anything absurd
RECENT = 20  # rounds kept in the recent list
TOP = 10  # rows in the best-scores table
WINS_KEEP = 200  # names kept in the round-wins tally (readers show the first 10)
SEEN = 200  # result keys and round ids remembered so a round is not counted twice
NAME_MAX = 40


def empty_season() -> dict:
    return {
        "schema_version": 1,
        "updated_at": None,
        "rounds": 0,
        "wins": {"players": 0, "cloud": 0},
        "records": {
            "peak_ready_pods": None,
            "peak_requests_per_second": None,
            "longest_breach_seconds": None,
        },
        "top_scores": [],
        "most_wins": [],
        "recent": [],
        "processed_keys": [],
    }


def _num(value, default=0.0) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    return v if v == v and abs(v) != float("inf") else default


def _name(value) -> str:
    text = "".join(ch for ch in str(value or "?") if ch.isprintable())
    return text[:NAME_MAX] or "?"


def _record(current, value, round_id):
    if not isinstance(current, dict) or value > _num(current.get("value"), -1.0):
        return {"value": value, "round": round_id}
    return current


def apply_round(season: dict, result: dict, key: str, now: float) -> bool:
    """Fold one round result into the season. Returns False when the round was already counted."""
    if not isinstance(result, dict):
        raise ValueError("round file is not a JSON object")
    # Saving twice gives two keys for one round, so the round identity is remembered too.
    round_tag = f"round:{result.get('round')}:{result.get('started_at')}"
    if key in season["processed_keys"] or round_tag in season["processed_keys"]:
        return False
    if result.get("schema_version") != 1:
        raise ValueError("unknown schema_version")
    winner = result.get("winner")
    if winner not in ("players", "cloud"):
        raise ValueError("round has no winner")

    round_id = int(_num(result.get("round")))
    board = result.get("leaderboard")
    leaders = [row for row in board if isinstance(row, dict)] if isinstance(board, list) else []
    # MVP: the best human; a labeled bot only when no human is on the board (as D-058 awards).
    humans = [row for row in leaders if not row.get("bot")]
    top = humans[0] if humans else (leaders[0] if leaders else None)
    pods = int(_num(result.get("peak_ready_pods")))
    rps = round(_num(result.get("peak_requests_per_second")), 1)
    breach = round(_num(result.get("max_breach_seconds")), 1)

    season["rounds"] += 1
    season["wins"][winner] += 1
    rec = season["records"]
    rec["peak_ready_pods"] = _record(rec["peak_ready_pods"], pods, round_id)
    rec["peak_requests_per_second"] = _record(rec["peak_requests_per_second"], rps, round_id)
    rec["longest_breach_seconds"] = _record(rec["longest_breach_seconds"], breach, round_id)

    # Best single-round score per name (bots stay labeled, D-023).
    best = {(r["name"], r["bot"]): r for r in season["top_scores"]}
    for row in leaders:
        entry = {
            "name": _name(row.get("name")),
            "bot": bool(row.get("bot")),
            "score": int(_num(row.get("score"))),
            "round": round_id,
        }
        k = (entry["name"], entry["bot"])
        if k not in best or entry["score"] > best[k]["score"]:
            best[k] = entry
    season["top_scores"] = sorted(best.values(), key=lambda r: (-r["score"], r["name"]))[:TOP]

    # Round wins for the top player of a round the players won (MVP of a won round).
    if winner == "players" and top is not None:
        wins = {(r["name"], r["bot"]): r for r in season["most_wins"]}
        k = (_name(top.get("name")), bool(top.get("bot")))
        row = wins.setdefault(k, {"name": k[0], "bot": k[1], "wins": 0})
        row["wins"] += 1
        ranked = sorted(wins.values(), key=lambda r: (-r["wins"], r["name"]))
        season["most_wins"] = ranked[:WINS_KEEP]

    season["recent"].insert(
        0,
        {
            "round": round_id,
            "winner": winner,
            "ended_at": _num(result.get("ended_at"), None),
            "duration_s": round(_num(result.get("duration_s")), 1),
            "peak_ready_pods": pods,
            "peak_requests_per_second": rps,
            "players": int(_num(result.get("players"))),
            "humans": int(_num(result.get("humans"))),
            "mvp": _name(top.get("name")) if top else None,
            "key": key,
        },
    )
    del season["recent"][RECENT:]
    season["processed_keys"] += [key, round_tag]
    del season["processed_keys"][: -2 * SEEN]
    season["updated_at"] = now
    return True


def _rows(value, fields) -> list:
    """Keep only list entries that are objects with the given fields."""
    if not isinstance(value, list):
        return []
    return [r for r in value if isinstance(r, dict) and all(f in r for f in fields)]


def normalise(data) -> dict:
    """Bring a stored season into the current shape; unknown or broken parts start empty."""
    base = empty_season()
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        return base
    base["updated_at"] = data.get("updated_at")
    base["rounds"] = int(_num(data.get("rounds")))
    wins = data.get("wins") if isinstance(data.get("wins"), dict) else {}
    base["wins"] = {side: int(_num(wins.get(side))) for side in ("players", "cloud")}
    records = data.get("records") if isinstance(data.get("records"), dict) else {}
    for name in base["records"]:
        rec = records.get(name)
        if isinstance(rec, dict) and "value" in rec:
            base["records"][name] = {"value": _num(rec["value"]), "round": rec.get("round")}
    base["top_scores"] = _rows(data.get("top_scores"), ("name", "bot", "score"))
    base["most_wins"] = _rows(data.get("most_wins"), ("name", "bot", "wins"))
    base["recent"] = _rows(data.get("recent"), ("round", "winner"))
    keys = data.get("processed_keys")
    base["processed_keys"] = (
        [k for k in keys if isinstance(k, str)] if isinstance(keys, list) else []
    )
    return base


def _load_season(s3, bucket: str, now: float) -> dict:
    try:
        obj = s3.get_object(Bucket=bucket, Key=SEASON_KEY)
    except s3.exceptions.NoSuchKey:
        return empty_season()
    raw = obj["Body"].read()
    try:
        return normalise(json.loads(raw))
    except ValueError:
        # Keep the damaged file for a human to read, then start a new season.
        backup = f"season/corrupt-{int(now)}.json"
        s3.put_object(Bucket=bucket, Key=backup, Body=raw, ContentType="application/json")
        log.warning("season: %s was not JSON; kept as %s, new season started", SEASON_KEY, backup)
        return empty_season()


def _round_keys(event: dict):
    for record in event.get("Records") or []:
        s3info = record.get("s3") or {}
        bucket = (s3info.get("bucket") or {}).get("name")
        key = urllib.parse.unquote_plus((s3info.get("object") or {}).get("key", ""))
        if bucket and key.startswith(RESULT_PREFIX) and key.endswith(".json"):
            yield bucket, key


def process(event: dict, s3, now: float | None = None) -> dict:
    now = time.time() if now is None else now
    counted, skipped = 0, 0
    for bucket, key in _round_keys(event):
        try:
            obj = s3.get_object(Bucket=bucket, Key=key)
        except s3.exceptions.NoSuchKey:
            log.warning("season: %s was deleted before it was read, skipped", key)
            skipped += 1
            continue
        if obj.get("ContentLength", 0) > MAX_ROUND_BYTES:
            log.warning("season: %s is too large, skipped", key)
            skipped += 1
            continue
        try:
            result = json.loads(obj["Body"].read())
            season = _load_season(s3, bucket, now)
            changed = apply_round(season, result, key, now)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            # A bad round file is skipped, not retried; JSONDecodeError is a ValueError.
            log.warning("season: %s skipped: %s", key, exc)
            skipped += 1
            continue
        if not changed:
            skipped += 1
            continue
        s3.put_object(
            Bucket=bucket,
            Key=SEASON_KEY,
            Body=json.dumps(season, separators=(",", ":")).encode(),
            ContentType="application/json",
        )
        counted += 1
        log.info(
            "season: counted %s; rounds=%d players=%d cloud=%d",
            key,
            season["rounds"],
            season["wins"]["players"],
            season["wins"]["cloud"],
        )
    return {"counted": counted, "skipped": skipped}


def handler(event, context):  # Lambda entry point
    import boto3

    return process(event, boto3.client("s3"))
