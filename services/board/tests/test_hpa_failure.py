"""An HPA-only read failure must be reported and must keep the last good HPA line."""

import asyncio
from types import SimpleNamespace


def test_fr_b_08_hpa_failure_is_reported(mod, monkeypatch):
    good = {"desired": 3}
    b = SimpleNamespace(
        s=SimpleNamespace(k8s_mode=True),
        cluster={"pods": [], "nodes": [], "hpa": good},
        k8s_error=None,
        cluster_reader=lambda s: {"pods": [1], "nodes": [], "hpa": None, "hpa_error": "HPA Boom"},
        _logged={},
    )
    b.log_error = lambda where, error: mod.Board.log_error(b, where, error)

    async def stop(_):
        b.s.k8s_mode = False

    monkeypatch.setattr(mod.asyncio, "sleep", stop)
    asyncio.run(mod.poll_cluster(b))
    assert b.k8s_error == "HPA Boom"
    assert b.cluster == {"pods": [1], "nodes": [], "hpa": good}
