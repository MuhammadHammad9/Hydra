"""Reading Kubernetes for the board (PRD 8.4 pod states, 10.3). Blocking: call via to_thread."""


def map_cluster(pod_items, node_items, hpa):
    """Turn Kubernetes objects into the board's `pods`, `nodes` and `hpa` (8.4, 10.3)."""
    pods = []
    for p in pod_items:
        conds = {c.type: c for c in (p.status.conditions or [])}
        if p.metadata.deletion_timestamp is not None:
            state, reason = "terminating", None
        elif not p.spec.node_name:
            sched = conds.get("PodScheduled")
            state, reason = "pending", (sched.message or "")[:120] if sched else None
        elif conds.get("Ready") is not None and conds["Ready"].status == "True":
            state, reason = "ready", None
        else:
            state, reason = "starting", None
        pods.append(
            {
                "name": p.metadata.name,
                "node": p.spec.node_name or None,
                "state": state,
                "reason": reason,
                # D-063: restarts feed the incident timeline; the snapshot leaves them out
                "restarts": sum(
                    int(getattr(cs, "restart_count", 0) or 0)
                    for cs in (getattr(p.status, "container_statuses", None) or [])
                ),
            }
        )
    nodes = []
    for n in node_items:
        ready = any(c.type == "Ready" and c.status == "True" for c in (n.status.conditions or []))
        short = n.metadata.name.removeprefix("agent-")[:10]
        nodes.append({"name": n.metadata.name, "short": short, "ready": ready})
    hpa_out = None
    if hpa is not None:
        cpu = None
        for m in hpa.status.current_metrics or []:
            res = getattr(m, "resource", None)
            if res is not None and res.name == "cpu" and res.current is not None:
                cpu = res.current.average_utilization
        hpa_out = {
            "current": hpa.status.current_replicas,
            "desired": hpa.status.desired_replicas,
            "min": hpa.spec.min_replicas,
            "max": hpa.spec.max_replicas,
            "cpu": cpu,
        }
    return {"pods": pods, "nodes": nodes, "hpa": hpa_out}


_k8s = {}


def read_cluster(settings) -> dict:
    """Blocking read of pods, nodes and the HPA (run through to_thread; 10.3)."""
    from kubernetes import client, config

    if "core" not in _k8s:
        config.load_incluster_config()
        _k8s["core"], _k8s["hpa"] = client.CoreV1Api(), client.AutoscalingV2Api()
    pods = _k8s["core"].list_namespaced_pod(
        settings.namespace, label_selector="app=storm-api", _request_timeout=5
    )
    nodes = _k8s["core"].list_node(_request_timeout=5)
    hpa_error = None
    try:
        hpa = _k8s["hpa"].read_namespaced_horizontal_pod_autoscaler(
            "storm-api", settings.namespace, _request_timeout=5
        )
    except Exception as exc:  # pods and nodes are still worth showing; the poller reports it
        hpa, hpa_error = None, f"HPA {type(exc).__name__}"
    out = map_cluster(pods.items, nodes.items, hpa)
    if hpa_error:
        out["hpa_error"] = hpa_error
    return out
