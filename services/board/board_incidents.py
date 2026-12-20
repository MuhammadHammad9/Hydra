"""Incident timeline for the board: self-healing measured from what the cluster reports (D-063).

Pure logic: no I/O, no clock. The board passes every successful Kubernetes read (pods, nodes,
HPA, as `map_cluster` returns them) together with the time of the read.

Definitions (docs/ideas-plan.md):
- MTTD = detected_at - lost_at: from the last read that saw the target healthy to the first read
  that saw it unhealthy or gone.
- MTTR = recovered_at - lost_at: from that last healthy read to the read where capacity is back.

Both are bounded below by the read period and by how long Kubernetes takes to call a node
NotReady (node-monitor-grace-period), so they measure what the cluster reports, not the instant a
machine died.
"""

from collections import deque

OPEN_MAX = 10  # open incidents tracked at once; more are not opened
ROUND_MAX = 20  # incidents kept for the saved round
SNAPSHOT_MAX = 5  # incidents in each snapshot, newest first
OPEN_EXPIRE_S = 900.0  # an incident that never heals stops being tracked after 15 minutes
TRACK_MAX = 200  # pods and nodes remembered between reads
FLOOR_LEARN_S = 120.0  # the steady Ready node count is learned in the first two minutes
# The steady cluster is the server plus the ASG minimum of one worker (D-013). A board started
# during the finale must not learn 4 nodes as steady and then call the scale-in a lost machine.
NODE_FLOOR_CAP = 2
# The pod list and the HPA are separate reads, so a scale-down can show a pod gone before the
# HPA's desired count falls, and the HPA can fall a read before the pod goes. Pods that leave
# within this window of a fall in `desired` are a scale-down, not an incident.
SCALE_DOWN_GRACE_S = 30.0


def short_duration(seconds: float) -> str:
    """4m 12s, 38s, 1h 02m."""
    s = max(0, int(round(seconds)))
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m {s % 60:02d}s"
    return f"{s // 3600}h {s % 3600 // 60:02d}m"


def _public(inc):
    return {k: v for k, v in inc.items() if not k.startswith("_")}


class IncidentTracker:
    """Opens `node_lost` and `pod_restart` incidents and closes them when capacity is back."""

    def __init__(self, floor_cap: int = NODE_FLOOR_CAP):
        self.floor_cap = floor_cap
        self._scale_down_at = None  # last time the HPA's desired count fell
        self.next_id = 0
        self.open = []  # incident dicts, oldest first
        self.recent = deque(maxlen=ROUND_MAX)  # newest last, across rounds (the snapshot reads it)
        self.round = []  # incidents opened since the round began, at most ROUND_MAX
        self._nodes = None  # name -> (ready, short, last_ready_at); None before the first read
        self._pods = {}  # name -> (state, restarts, node, last_ready_at)
        self._node_floor = None  # steady Ready node count; dropping below it is a loss
        self._ready_pods = 0
        self._desired = None
        self._last_read = None
        self._first_read = None
        self._node_of = {}  # incident id -> full node name, for node_lost incidents

    # ---- public --------------------------------------------------------------------------------
    def start_round(self):
        self.round = []

    def snapshot(self):
        return [_public(i) for i in reversed(list(self.recent)[-SNAPSHOT_MAX:])]

    def round_list(self):
        return [_public(i) for i in self.round]

    def observe(self, now, cluster):
        """Take one cluster read. Returns feed lines: a list of (kind, text)."""
        pods = cluster.get("pods") or []
        nodes = cluster.get("nodes") or []
        hpa = cluster.get("hpa") or {}
        lines = []
        node_ready = {n["name"]: bool(n.get("ready")) for n in nodes}
        ready_nodes = sum(node_ready.values())
        ready_pods = sum(1 for p in pods if p.get("state") == "ready")
        desired = hpa.get("desired") if isinstance(hpa, dict) else None
        first = self._nodes is None
        if first:
            self._first_read = now
            self._node_floor = min(ready_nodes, self.floor_cap)
        else:
            self._nodes_lost(now, nodes, node_ready, ready_nodes, lines)
            self._pods_lost(now, pods, node_ready, ready_pods, desired, lines)
        self._heal(now, node_ready, ready_nodes, pods, ready_pods, lines)
        self._expire(now, ready_nodes)
        self._remember(now, nodes, pods)
        self._ready_pods, self._desired, self._last_read = ready_pods, desired, now
        return lines

    # ---- detection -----------------------------------------------------------------------------
    def _open_targets(self, kind):
        return {i["target"] for i in self.open if i["kind"] == kind}

    def _nodes_lost(self, now, nodes, node_ready, ready_nodes, lines):
        if ready_nodes >= (self._node_floor or 0):
            return  # a machine leaving above the floor is a scale-in, not an incident
        open_now = self._open_targets("node_lost")
        for name, (was_ready, short, last_ready) in self._nodes.items():
            if not was_ready or node_ready.get(name, False) or short in open_now:
                continue
            inc = self._new("node_lost", short, last_ready, now, node=name)
            if inc is not None:
                inc["_need"] = self._node_floor
                lines.append(("incident", f"Machine lost: {short}"))

    def _pods_lost(self, now, pods, node_ready, ready_pods, desired, lines):
        current = {p["name"]: p for p in pods}
        open_now = self._open_targets("pod_restart")
        if desired is not None and self._desired is not None and desired < self._desired:
            self._scale_down_at = now
        scaled_down = (
            self._scale_down_at is not None and now - self._scale_down_at <= SCALE_DOWN_GRACE_S
        )
        for name, (state, restarts, node, last_ready) in self._pods.items():
            if state != "ready" or name in open_now:
                continue
            if node is not None and not node_ready.get(node, False):
                continue  # its machine is down: the node incident covers it
            p = current.get(name)
            if p is not None and p.get("state") != "terminating":
                failed = (p.get("restarts") or 0) > restarts or p.get("state") != "ready"
            else:  # deleted or terminating: a failure only if capacity fell without a scale-down
                failed = not scaled_down and ready_pods < self._ready_pods
            if failed:
                inc = self._new("pod_restart", name, last_ready, now)
                if inc is not None:
                    inc["_need"] = self._ready_pods
                    lines.append(("incident", f"Pod down: {name[-5:]}"))

    def _new(self, kind, target, lost_at, now, node=None):
        if len(self.open) >= OPEN_MAX:
            return None
        self.next_id += 1
        lost_at = lost_at if lost_at is not None else (self._last_read or now)
        inc = {
            "id": self.next_id,
            "kind": kind,
            "target": str(target)[:63],
            "lost_at": round(lost_at, 1),
            "detected_at": round(now, 1),
            "recovered_at": None,
            "mttd_s": round(now - lost_at, 1),
            "mttr_s": None,
            "state": "open",
        }
        self.recent.append(inc)
        if len(self.round) < ROUND_MAX:
            self.round.append(inc)
        self.open.append(inc)
        if node is not None:
            self._node_of[inc["id"]] = node
        return inc

    # ---- recovery and memory -------------------------------------------------------------------
    def _heal(self, now, node_ready, ready_nodes, pods, ready_pods, lines):
        ready_pod_names = {p["name"] for p in pods if p.get("state") == "ready"}
        still = []
        for inc in self.open:
            if inc["kind"] == "node_lost":
                node = self._node_of.get(inc["id"])
                back = node_ready.get(node, False) or ready_nodes >= inc["_need"]
            else:
                back = inc["target"] in ready_pod_names or ready_pods >= inc["_need"]
            if back:
                inc["recovered_at"] = round(now, 1)
                inc["mttr_s"] = round(now - inc["lost_at"], 1)
                inc["state"] = "recovered"
                self._forget(inc)
                lines.append(("healed", f"Self-healed in {short_duration(inc['mttr_s'])}"))
            else:
                still.append(inc)
        self.open = still

    def _expire(self, now, ready_nodes):
        keep = []
        for inc in self.open:
            if now - inc["detected_at"] > OPEN_EXPIRE_S:
                self._forget(inc)
                if inc["kind"] == "node_lost":
                    self._node_floor = ready_nodes  # the smaller cluster is the new steady state
            else:
                keep.append(inc)
        self.open = keep

    def _remember(self, now, nodes, pods):
        prev_nodes = self._nodes or {}
        self._nodes = {}
        for n in nodes[:TRACK_MAX]:
            ready = bool(n.get("ready"))
            last = now if ready else (prev_nodes.get(n["name"], (0, 0, None))[2])
            self._nodes[n["name"]] = (ready, n.get("short") or n["name"], last)
        prev_pods = self._pods
        self._pods = {}
        for p in pods[:TRACK_MAX]:
            ready = p.get("state") == "ready"
            last = now if ready else (prev_pods.get(p["name"], (0, 0, 0, None))[3])
            self._pods[p["name"]] = (p.get("state"), p.get("restarts") or 0, p.get("node"), last)
        # Learn the steady size in the first minutes (a worker may join just after the board
        # starts). Later scale-outs do not raise it, so their scale-in is not an incident.
        if now - self._first_read <= FLOOR_LEARN_S and not self.open:
            ready = sum(1 for n in nodes if n.get("ready"))
            self._node_floor = min(max(self._node_floor or 0, ready), self.floor_cap)

    def _forget(self, inc):
        inc.pop("_need", None)
        self._node_of.pop(inc["id"], None)
