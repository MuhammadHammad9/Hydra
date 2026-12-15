#!/usr/bin/env python3
"""Plan coverage check for Tap Storm.

Every requirement, test case, goal, risk and evidence item written in the PRD must be cited by at
least one task in plan.md, and every FR and NFR must also appear in docs/features.md. This script
proves that, so "the plan covers every feature" is a check and not a claim.

Usage
    python scripts/check_plan_coverage.py                 # summary, exit 1 on any gap
    python scripts/check_plan_coverage.py --matrix        # also rewrite docs/plan-traceability.md
    python scripts/check_plan_coverage.py --root DIR      # check another checkout

Reads (all under --root)
    docs/prd/05-functional-requirements.md   FR ids and priorities
    docs/prd/06-nonfunctional.md             NFR ids
    docs/prd/18-testing.md                   TC ids
    docs/prd/01-introduction.md              goals G1..G7
    docs/prd/20-risks-open-questions.md      risks R-01..R-18
    docs/prd/H-appendix-deliverables.md      evidence E-01..E-21
    plan.md                                  task blocks: "- [ ] **T-010** (B, 1 h) ..."
    docs/features.md                         feature register (FR and NFR ids, task ids)

Ranges are expanded: "FR-A-04 to FR-A-08", "TC-U-01..10", "E-03 to E-06" all work.
Standard library only; Python 3.10 or newer.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

# FR-A-04, NFR-PF-01, TC-B-02 with optional range "to"/".." (second id may omit its prefix).
TOKEN3 = re.compile(
    r"(?<![A-Za-z0-9-])(?P<pfx>NFR|FR|TC)-(?P<grp>[A-Z]{1,2})-(?P<a>\d{2})"
    r"(?:\s*(?:to|\.\.)\s*(?:(?P=pfx)-(?P=grp)-)?(?P<b>\d{2}))?"
)
# E-01, R-07 with optional range.
TOKEN2 = re.compile(
    r"(?<![A-Za-z0-9-])(?P<pfx>E|R)-(?P<a>\d{2})"
    r"(?:\s*(?:to|\.\.)\s*(?:(?P=pfx)-)?(?P<b>\d{2}))?(?![\d-])"
)
GOAL = re.compile(r"(?<![A-Za-z0-9-])G(?P<n>[1-7])\b")
TASK_ID = re.compile(r"\bT-\d{3}\b")
TASK_HEAD = re.compile(
    r"^- \[(?P<mark>[ x~])\] \*\*(?P<id>T-\d{3})\*\*\s*"
    r"\((?P<owner>A\+B|A|B),\s*(?P<hours>[\d.]+)\s*h\)"
)
PRIORITY = re.compile(r"\|\s*(Must|Should|Could)\s*\|", re.I)


def expand(text: str) -> set[str]:
    """Return every FR, NFR, TC, E, R and G id cited in text, with ranges expanded."""
    found: set[str] = set()
    for m in TOKEN3.finditer(text):
        low = int(m["a"])
        high = int(m["b"]) if m["b"] else low
        for n in range(low, max(low, high) + 1):
            found.add(f"{m['pfx']}-{m['grp']}-{n:02d}")
    for m in TOKEN2.finditer(text):
        low = int(m["a"])
        high = int(m["b"]) if m["b"] else low
        for n in range(low, max(low, high) + 1):
            found.add(f"{m['pfx']}-{n:02d}")
    for m in GOAL.finditer(text):
        found.add(f"G{m['n']}")
    return found


def table_rows(path: Path, id_pattern: str) -> dict[str, str]:
    """Map id -> full table row for every row that starts with an id matching id_pattern."""
    rows: dict[str, str] = {}
    rx = re.compile(rf"^\|\s*({id_pattern})\s*\|")
    for line in path.read_text(encoding="utf-8").splitlines():
        m = rx.match(line)
        if m:
            rows[m.group(1)] = line
    return rows


def cells(row: str) -> list[str]:
    return [c.strip() for c in row.strip().strip("|").split("|")]


def clip(text: str, n: int) -> str:
    text = text.replace("|", "/").replace("`", "")
    return text if len(text) <= n else text[: n - 1] + "…"


def parse_plan(path: Path):
    """Return (tasks, problems). tasks: id -> dict(mark, owner, hours, text, ids, milestone)."""
    tasks: dict[str, dict] = {}
    problems: list[str] = []
    current = None
    milestone = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        h = re.match(r"^###\s+(M\d+)\b", line)
        if h:
            milestone = h.group(1)
            current = None
            continue
        if line.startswith("#"):
            current = None
            continue
        t = TASK_HEAD.match(line)
        if t:
            tid = t["id"]
            if tid in tasks:
                problems.append(f"duplicate task id {tid}")
            current = tid
            tasks[tid] = {
                "mark": t["mark"],
                "owner": t["owner"],
                "hours": float(t["hours"]),
                "text": line,
                "milestone": milestone,
            }
            continue
        if current and line.strip():
            tasks[current]["text"] += "\n" + line
    for tid, t in tasks.items():
        t["ids"] = expand(t["text"])
        for label in ("Requirements:", "Acceptance:"):
            if label not in t["text"]:
                problems.append(f"{tid} has no '{label}' line")
    return tasks, problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--root", default=None, help="repository root (default: parent of scripts/)")
    ap.add_argument("--matrix", action="store_true", help="write docs/plan-traceability.md")
    args = ap.parse_args()
    root = Path(args.root) if args.root else Path(__file__).resolve().parent.parent
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

    prd = root / "docs" / "prd"
    inputs = {
        "fr": prd / "05-functional-requirements.md",
        "nfr": prd / "06-nonfunctional.md",
        "tc": prd / "18-testing.md",
        "goal": prd / "01-introduction.md",
        "risk": prd / "20-risks-open-questions.md",
        "ev": prd / "H-appendix-deliverables.md",
        "plan": root / "plan.md",
    }
    missing_files = [str(p) for p in inputs.values() if not p.exists()]
    if missing_files:
        print("missing input files:", *missing_files, sep="\n  ")
        return 2

    frs = table_rows(inputs["fr"], r"FR-[A-Z]-\d{2}")
    nfrs = table_rows(inputs["nfr"], r"NFR-[A-Z]{2}-\d{2}")
    tcs = table_rows(inputs["tc"], r"TC-[A-Z]-\d{2}")
    goals = table_rows(inputs["goal"], r"G[1-7]")
    risks = table_rows(inputs["risk"], r"R-\d{2}")
    evid = table_rows(inputs["ev"], r"E-\d{2}")
    tasks, problems = parse_plan(inputs["plan"])

    cited_by: dict[str, list[str]] = defaultdict(list)
    for tid, t in tasks.items():
        for i in sorted(t["ids"]):
            cited_by[i].append(tid)

    categories = (
        ("FR", frs),
        ("NFR", nfrs),
        ("TC", tcs),
        ("Goal", goals),
        ("Risk", risks),
        ("Evidence", evid),
    )
    known = set().union(*(set(rows) for _, rows in categories))
    unknown = sorted(i for i in cited_by if i not in known)

    prio = {}
    for i, r in frs.items():
        m = PRIORITY.search(r)
        prio[i] = m.group(1).title() if m else "?"
    counts: dict[str, int] = defaultdict(int)
    for p in prio.values():
        counts[p] += 1

    print(
        f"PRD ids found: {len(frs)} FR ({counts['Must']} Must, {counts['Should']} Should, "
        f"{counts['Could']} Could), {len(nfrs)} NFR, {len(tcs)} TC, {len(goals)} goals, "
        f"{len(risks)} risks, {len(evid)} evidence items"
    )
    done = sum(1 for t in tasks.values() if t["mark"] == "x")
    skipped = sum(1 for t in tasks.values() if t["mark"] == "~")
    print(
        f"plan.md: {len(tasks)} tasks ({done} done, {skipped} skipped, "
        f"{len(tasks) - done - skipped} open)"
    )

    by_owner: dict[str, float] = defaultdict(float)
    by_ms: dict[str, float] = defaultdict(float)
    for t in tasks.values():
        by_ms[t["milestone"]] += t["hours"]
        for o in t["owner"].split("+"):
            by_owner[o] += t["hours"]
    print("hours by milestone: " + ", ".join(f"{k} {v:g}" for k, v in sorted(by_ms.items())))
    print(
        "hours by student (shared tasks count for both): "
        + ", ".join(f"{k} {v:g}" for k, v in sorted(by_owner.items()))
        + f"; total task-hours {sum(t['hours'] for t in tasks.values()):g}"
    )

    failed = False
    for label, rows in categories:
        gap = sorted(i for i in rows if i not in cited_by)
        line = f"{label} coverage in plan.md: {len(rows) - len(gap)}/{len(rows)}"
        if gap:
            failed = True
            line += "  MISSING: " + ", ".join(gap)
        print(line)

    # features.md must cite every FR and NFR, and only existing task ids.
    feats = root / "docs" / "features.md"
    if feats.exists():
        ftext = feats.read_text(encoding="utf-8")
        fids = expand(ftext)
        fgap = sorted(i for i in list(frs) + list(nfrs) if i not in fids)
        total = len(frs) + len(nfrs)
        line = f"FR+NFR coverage in docs/features.md: {total - len(fgap)}/{total}"
        if fgap:
            failed = True
            line += "  MISSING: " + ", ".join(fgap)
        print(line)
        bad_tasks = sorted(set(TASK_ID.findall(ftext)) - set(tasks))
        if bad_tasks:
            failed = True
            print("task ids in docs/features.md that are not in plan.md:", ", ".join(bad_tasks))
    else:
        failed = True
        print("docs/features.md is missing")

    if unknown:
        failed = True
        print("ids cited in plan.md that do not exist in the PRD:", ", ".join(unknown))
    for p in problems:
        failed = True
        print("plan problem:", p)

    if args.matrix:
        out = root / "docs" / "plan-traceability.md"
        tl = lambda i: ", ".join(cited_by.get(i, [])) or "**none**"  # noqa: E731
        lines = [
            "# Plan traceability (generated)",
            "",
            "Generated by `python scripts/check_plan_coverage.py --matrix`. Do not edit by hand.",
            "Each row lists the plan.md tasks that cite the id. The PRD's own matrix is "
            "`docs/prd/E-appendix-traceability.md`; this one is built from the real plan.",
            "",
            f"## Functional requirements ({len(frs)})",
            "",
            "| ID | Priority | Requirement | PRD tests | Tasks in plan.md |",
            "|---|---|---|---|---|",
        ]
        for i, row in frs.items():
            c = cells(row)
            tests = ", ".join(sorted(x for x in expand(c[-1]) if x.startswith("TC-")))
            lines.append(f"| {i} | {prio[i]} | {clip(c[1], 110)} | {tests} | {tl(i)} |")
        lines += [
            "",
            f"## Non-functional requirements ({len(nfrs)})",
            "",
            "| ID | Requirement | Target | Tasks in plan.md |",
            "|---|---|---|---|",
        ]
        for i, row in nfrs.items():
            c = cells(row)
            target = clip(c[2], 70) if len(c) > 3 else ""
            lines.append(f"| {i} | {clip(c[1], 80)} | {target} | {tl(i)} |")
        lines += [
            "",
            f"## Test cases ({len(tcs)})",
            "",
            "| ID | Case | Run by (plan.md tasks) |",
            "|---|---|---|",
        ]
        for i, row in tcs.items():
            c = cells(row)
            lines.append(f"| {i} | {clip(c[1], 80)} | {tl(i)} |")
        lines += [
            "",
            f"## Goals ({len(goals)})",
            "",
            "| ID | Goal | Proven by (tasks) |",
            "|---|---|---|",
        ]
        for i, row in goals.items():
            lines.append(f"| {i} | {clip(cells(row)[1], 90)} | {tl(i)} |")
        lines += [
            "",
            f"## Risks ({len(risks)})",
            "",
            "| ID | Risk | Watched in (tasks) |",
            "|---|---|---|",
        ]
        for i, row in risks.items():
            lines.append(f"| {i} | {clip(cells(row)[1], 90)} | {tl(i)} |")
        lines += [
            "",
            f"## Evidence ({len(evid)})",
            "",
            "| ID | Evidence | Collected in (tasks) |",
            "|---|---|---|",
        ]
        for i, row in evid.items():
            lines.append(f"| {i} | {clip(cells(row)[1], 90)} | {tl(i)} |")
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"wrote {out.relative_to(root)}")

    print("plan coverage: " + ("GAPS FOUND" if failed else "COMPLETE"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
