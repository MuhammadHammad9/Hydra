"""Build synthetic request events for the board without a real API."""

import json


def event(ms, player="p1", pod="storm-api-a", node="agent-1", heavy=False, color="#4dabff"):
    return json.dumps(
        {
            "v": 1,
            "t": 0.0,
            "p": player,
            "c": color,
            "pod": pod,
            "node": node,
            "ms": ms,
            "rtt": 0.0,
            "h": heavy,
        }
    )


def feed(board, now, values, **kw):
    """Add one event per value in `values`, all received at `now`."""
    for ms in values:
        board.add_event(event(ms, **kw), now)
