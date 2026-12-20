"""Static checks of the Terraform in infra/ (D-062, T-046; AGENTS.md "no wildcards in IAM").

Pure Python: reads the .tf text, needs no terraform binary and no AWS access.
"""

import re
from pathlib import Path

import pytest

INFRA = Path(__file__).resolve().parents[2] / "infra"
PREFIX = '"${var.project_name}-'


def tf_text() -> str:
    files = sorted(INFRA.glob("*.tf"))
    assert files, "no .tf files found"
    return "\n".join(f.read_text(encoding="utf-8") for f in files)


def strip_comments(text: str) -> str:
    # Drop '#' and '//' comments that start a line or follow whitespace, outside strings
    # well enough for these files (no '#' inside the strings this test inspects).
    return re.sub(r"(?m)(^|\s)(#|//).*$", r"\1", text)


TEXT = strip_comments(tf_text())


def block_body(text: str, start: int) -> str:
    """Return the text inside the braces that open at or after `start` (brace matched)."""
    open_at = text.index("{", start)
    depth = 0
    for i in range(open_at, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[open_at + 1 : i]
    raise AssertionError("unbalanced braces")


def blocks(kind: str, rtype: str) -> dict[str, str]:
    """Map name -> body for every `<kind> "<rtype>" "<name>" {` block."""
    found = {}
    for m in re.finditer(rf'(?m)^{kind}\s+"{rtype}"\s+"([^"]+)"\s*\{{', TEXT):
        found[m.group(1)] = block_body(TEXT, m.start())
    return found


def one(kind: str, rtype: str, name: str) -> str:
    found = blocks(kind, rtype)
    assert name in found, f'{kind} "{rtype}" "{name}" not found'
    return found[name]


def attr(body: str, key: str) -> str | None:
    m = re.search(rf"(?m)^\s*{key}\s*=\s*(.+?)\s*$", body)
    return m.group(1) if m else None


def test_d_062_no_wildcard_iam_actions():
    actions = re.findall(r'(?i)\bactions?\s*=\s*(\[[^\]]*\]|"[^"]*")', TEXT)
    assert actions, "expected IAM policy statements in infra/"
    for value in actions:
        for item in re.findall(r'"([^"]*)"', value):
            assert "*" not in item, f"wildcard IAM action {item!r}"
    # NotAction with Allow is an inverted wildcard; none is expected.
    assert not re.search(r"\bNotAction\b", TEXT)


def test_d_062_alarm_names_carry_project_prefix():
    alarms = blocks("resource", "aws_cloudwatch_metric_alarm")
    assert {"asg_scaled_out", "alb_unhealthy", "target_5xx", "season_errors"} <= set(alarms)
    for name, body in alarms.items():
        value = attr(body, "alarm_name")
        assert value and value.startswith(PREFIX), f"{name}: alarm_name {value!r}"
        assert "aws_sns_topic.alerts" in body or "local.alarm_actions" in body, name


def test_d_062_dashboard_and_topic_names_carry_project_prefix():
    assert "${var.project_name}-live" in TEXT
    dash = one("resource", "aws_cloudwatch_dashboard", "live")
    assert "jsonencode" in dash
    topic = one("resource", "aws_sns_topic", "alerts")
    assert attr(topic, "name") == '"${var.project_name}-alerts"'


def test_d_062_season_alarm_and_widget_follow_the_season_switch():
    alarm = one("resource", "aws_cloudwatch_metric_alarm", "season_errors")
    assert attr(alarm, "count") == "local.season"
    assert re.search(r"local\.season\s*==\s*1\s*\?\s*local\.season_widgets\s*:\s*\[\]", TEXT)


def test_d_062_results_bucket_versioning_enabled():
    body = one("resource", "aws_s3_bucket_versioning", "results")
    assert "aws_s3_bucket.results" in body
    assert attr(body, "status") == '"Enabled"'
    bucket = one("resource", "aws_s3_bucket", "results")
    assert attr(bucket, "force_destroy") == "true", "destroy must still empty a versioned bucket"


def test_d_062_results_bucket_lifecycle_rules():
    body = one("resource", "aws_s3_bucket_lifecycle_configuration", "results")
    rules = [block_body(body, m.start()) for m in re.finditer(r"(?m)^\s*rule\s*\{", body)]
    assert len(rules) >= 2
    results = [r for r in rules if re.search(r'prefix\s*=\s*"results/"', r)]
    assert len(results) == 1
    rr = results[0]
    assert re.search(r'days\s*=\s*30\s+storage_class\s*=\s*"STANDARD_IA"', rr)
    assert re.search(r"expiration\s*\{\s*days\s*=\s*90\s*\}", rr)
    # The current season file is never expired: no rule names season/ with an expiration.
    for r in rules:
        if "season/" in r:
            assert not re.search(r"expiration\s*\{\s*days", r)
    assert re.search(r"noncurrent_days\s*=\s*30", body)
    assert re.search(r"days_after_initiation\s*=\s*7", body)
    for r in rules:
        assert attr(r, "status") == '"Enabled"'


def test_d_062_alert_email_default_empty_and_sensitive():
    var = re.search(r'(?m)^variable\s+"alert_email"\s*\{', TEXT)
    assert var
    body = block_body(TEXT, var.start())
    assert attr(body, "default") == '""'
    assert attr(body, "sensitive") == "true"
    sub = one("resource", "aws_sns_topic_subscription", "email")
    assert re.search(r'var\.alert_email\s*!=\s*""', attr(sub, "count") or "")


def test_d_062_no_email_address_in_tracked_terraform():
    assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}", tf_text())


def test_d_062_prewarm_is_off_by_default():
    for name in ("prewarm_at", "prewarm_workers"):
        assert re.search(rf'(?m)^variable\s+"{name}"\s*\{{', TEXT), name
    var = re.search(r'(?m)^variable\s+"prewarm_at"\s*\{', TEXT)
    assert attr(block_body(TEXT, var.start()), "default") == '""'
    schedules = blocks("resource", "aws_autoscaling_schedule")
    assert schedules, "expected the pre-warm scheduled actions"
    for name, body in schedules.items():
        count = attr(body, "count") or ""
        assert re.search(r'var\.prewarm_at\s*==\s*""\s*\?\s*0\s*:\s*1', count), name
        assert attr(body, "scheduled_action_name").startswith(PREFIX), name


@pytest.mark.parametrize(
    "key,value",
    [
        ("min_size", "1"),
        ("desired_capacity", "1"),
        ("max_size", "3"),
        ("health_check_type", '"EC2"'),
    ],
)
def test_d_062_worker_group_limits_unchanged(key, value):
    body = one("resource", "aws_autoscaling_group", "agents")
    assert attr(body, key) == value


def test_d_062_worker_group_collects_group_metrics():
    body = one("resource", "aws_autoscaling_group", "agents")
    assert attr(body, "metrics_granularity") == '"1Minute"'
    assert attr(body, "enabled_metrics")
    assert '"GroupInServiceInstances"' in TEXT and '"GroupDesiredCapacity"' in TEXT
