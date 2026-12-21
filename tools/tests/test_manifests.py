"""Static checks of the reference manifests in k8s/ (TC-K-01..04, D-024..D-036)."""

from pathlib import Path

import pytest
import yaml

K8S = Path(__file__).resolve().parents[2] / "k8s"


def load_all() -> list[dict]:
    docs = []
    for f in sorted(K8S.glob("*.yaml")):
        docs += [d for d in yaml.safe_load_all(f.read_text(encoding="utf-8")) if d]
    return docs


def find(kind: str, name: str) -> dict:
    for d in load_all():
        if d["kind"] == kind and d["metadata"]["name"] == name:
            return d
    raise AssertionError(f"{kind}/{name} not found")


def container(deploy: dict) -> dict:
    return deploy["spec"]["template"]["spec"]["containers"][0]


def env_of(c: dict) -> dict:
    return {e["name"]: e for e in c["env"]}


def test_tc_k_01_objects_exist_in_namespace_storm():
    kinds = {(d["kind"], d["metadata"]["name"]) for d in load_all()}
    for want in [
        ("Namespace", "storm"),
        ("Deployment", "server-reserve"),
        ("Deployment", "redis"),
        ("Deployment", "storm-api"),
        ("Deployment", "storm-board"),
        ("Service", "redis"),
        ("Service", "storm-api"),
        ("Service", "storm-board"),
        ("Ingress", "storm"),
        ("NetworkPolicy", "redis-allow-app-only"),
        ("HorizontalPodAutoscaler", "storm-api"),
    ]:
        assert want in kinds
    for d in load_all():
        if d["kind"] not in ("Namespace", "ClusterRole", "ClusterRoleBinding"):
            assert d["metadata"]["namespace"] == "storm", d["metadata"]["name"]


def test_k8s_no_unexpected_placeholders():
    text = "\n".join(f.read_text(encoding="utf-8") for f in K8S.glob("*.yaml"))
    found = {w for w in text.replace('"', " ").split() if "YOUR_" in w or "REPLACE_" in w}
    # A subset: the human fills these in at deploy time (T-041), after which none remain.
    assert found <= {
        "YOUR_DOCKERHUB_USER/storm-api:1.0",
        "YOUR_DOCKERHUB_USER/storm-board:1.0",
        "REPLACE_WITH_RESULTS_BUCKET",
    }


def test_tc_k_02_api_has_no_replicas_and_cpu_250m_500m():
    api = find("Deployment", "storm-api")
    assert "replicas" not in api["spec"]
    res = container(api)["resources"]
    assert res["requests"]["cpu"] == "250m"
    assert res["limits"]["cpu"] == "500m"


def test_tc_k_02_board_has_exactly_one_replica():
    assert find("Deployment", "storm-board")["spec"]["replicas"] == 1


def test_tc_k_03_api_topology_spread_over_hostnames():
    spec = find("Deployment", "storm-api")["spec"]["template"]["spec"]
    (t,) = spec["topologySpreadConstraints"]
    assert t["maxSkew"] == 1
    assert t["topologyKey"] == "kubernetes.io/hostname"
    assert t["whenUnsatisfiable"] == "ScheduleAnyway"


def test_tc_k_04_api_downward_api_env():
    env = env_of(container(find("Deployment", "storm-api")))
    assert env["POD_NAME"]["valueFrom"]["fieldRef"]["fieldPath"] == "metadata.name"
    assert env["NODE_NAME"]["valueFrom"]["fieldRef"]["fieldPath"] == "spec.nodeName"


@pytest.mark.parametrize(
    ("name", "path"),
    [("storm-api", "/api/health"), ("storm-board", "/healthz"), ("storm-bots", "/healthz")],
)
def test_d036_probe_numbers(name, path):
    c = container(find("Deployment", name))
    r, lv = c["readinessProbe"], c["livenessProbe"]
    assert r["httpGet"]["path"] == lv["httpGet"]["path"] == path
    assert (r["periodSeconds"], r["timeoutSeconds"], r["failureThreshold"]) == (5, 3, 3)
    assert (lv["initialDelaySeconds"], lv["periodSeconds"]) == (10, 10)
    assert (lv["timeoutSeconds"], lv["failureThreshold"]) == (5, 6)


@pytest.mark.parametrize("name", ["storm-api", "storm-board", "storm-bots", "redis"])
def test_d024_container_security_context(name):
    deploy = find("Deployment", name)
    c = container(deploy)
    sc = c["securityContext"]
    assert sc["runAsNonRoot"] is True
    assert sc["allowPrivilegeEscalation"] is False
    assert sc["readOnlyRootFilesystem"] is True
    assert sc["capabilities"]["drop"] == ["ALL"]
    if name != "redis":
        assert sc["runAsUser"] == 10001
        vols = {v["name"]: v for v in deploy["spec"]["template"]["spec"]["volumes"]}
        assert "emptyDir" in vols["tmp"]
        assert {"name": "tmp", "mountPath": "/tmp"} in c["volumeMounts"]


def test_d024_api_and_redis_mount_no_service_account_token():
    for name in ("storm-api", "redis"):
        spec = find("Deployment", name)["spec"]["template"]["spec"]
        assert spec["automountServiceAccountToken"] is False


def test_d026_board_uses_its_service_account_and_has_no_inline_resources_gap():
    spec = find("Deployment", "storm-board")["spec"]["template"]["spec"]
    assert spec["serviceAccountName"] == "storm-board"
    res = container(find("Deployment", "storm-board"))["resources"]
    assert res["requests"] == {"cpu": "100m", "memory": "128Mi"}
    assert res["limits"] == {"cpu": "500m", "memory": "256Mi"}


def test_d026_d041_rbac_verbs_are_exactly_the_documented_ones():
    role = find("Role", "storm-board-reader")
    assert role["metadata"]["namespace"] == "storm"
    rules = {
        (tuple(r["apiGroups"]), tuple(r["resources"])): tuple(r["verbs"]) for r in role["rules"]
    }
    assert rules == {
        (("",), ("pods",)): ("get", "list", "watch"),
        (("autoscaling",), ("horizontalpodautoscalers",)): ("get", "list"),
    }
    (n,) = find("ClusterRole", "storm-board-nodes")["rules"]
    assert (n["apiGroups"], n["resources"], n["verbs"]) == ([""], ["nodes"], ["get", "list"])
    for kind, name in (
        ("RoleBinding", "storm-board-reader"),
        ("ClusterRoleBinding", "storm-board-nodes"),
    ):
        b = find(kind, name)
        assert b["subjects"] == [
            {"kind": "ServiceAccount", "name": "storm-board", "namespace": "storm"}
        ]
        assert b["roleRef"]["name"] == name


def test_d027_networkpolicy_selects_redis_and_admits_only_api_and_board():
    np = find("NetworkPolicy", "redis-allow-app-only")["spec"]
    assert np["podSelector"]["matchLabels"] == {"app": "redis"}
    assert np["policyTypes"] == ["Ingress"]
    (rule,) = np["ingress"]
    (expr,) = rule["from"][0]["podSelector"]["matchExpressions"]
    assert expr["key"] == "app" and expr["operator"] == "In"
    assert sorted(expr["values"]) == ["storm-api", "storm-board"]
    assert [(p["port"], p["protocol"]) for p in rule["ports"]] == [(6379, "TCP")]


def test_d028_host_key_comes_from_the_secret_not_a_literal():
    e = env_of(container(find("Deployment", "storm-board")))["HOST_KEY"]
    assert "value" not in e
    assert e["valueFrom"]["secretKeyRef"] == {"name": "storm-secrets", "key": "host-key"}


def test_board_env_names_match_the_code_and_k8s_mode_is_on():
    env = env_of(container(find("Deployment", "storm-board")))
    for name in (
        "K8S_MODE",
        "NAMESPACE",
        "RESULTS_BUCKET",
        "AWS_REGION",
        "PUBLIC_URL",
        "REDIS_URL",
    ):
        assert name in env
    assert env["K8S_MODE"]["value"] == "on"
    assert env["NAMESPACE"]["value"] == "storm"


def test_d_056_board_secrets_come_from_the_secret_never_a_literal():
    env = env_of(container(find("Deployment", "storm-board")))
    for name, key in (("HOST_KEY", "host-key"), ("ADMIN_PASSWORD_HASH", "admin-password-hash")):
        assert "value" not in env[name], name
        ref = env[name]["valueFrom"]["secretKeyRef"]
        assert (ref["name"], ref["key"]) == ("storm-secrets", key)


def test_d_065_bots_are_isolated_and_only_the_board_reaches_them():
    deploy = find("Deployment", "storm-bots")
    spec = deploy["spec"]["template"]["spec"]
    assert deploy["spec"]["replicas"] == 1 and spec["automountServiceAccountToken"] is False
    assert all("valueFrom" not in e for e in container(deploy)["env"])  # no secret
    (rule,) = find("NetworkPolicy", "bots-allow-board-only")["spec"]["ingress"]
    assert rule["from"] == [{"podSelector": {"matchLabels": {"app": "storm-board"}}}]
    assert env_of(container(find("Deployment", "storm-board")))["BOTS_URL"]["value"] == (
        "http://storm-bots"
    )


def test_d035_d012_hpa():
    h = find("HorizontalPodAutoscaler", "storm-api")["spec"]
    assert (h["minReplicas"], h["maxReplicas"]) == (2, 10)
    assert h["scaleTargetRef"]["name"] == "storm-api"
    assert h["metrics"][0]["resource"]["target"]["averageUtilization"] == 50
    up, down = h["behavior"]["scaleUp"], h["behavior"]["scaleDown"]
    assert up["stabilizationWindowSeconds"] == 0 and up["selectPolicy"] == "Max"
    assert {(p["type"], p["value"], p["periodSeconds"]) for p in up["policies"]} == {
        ("Percent", 100, 15),
        ("Pods", 4, 15),
    }
    assert down["stabilizationWindowSeconds"] == 60
    assert [(p["type"], p["value"], p["periodSeconds"]) for p in down["policies"]] == [
        ("Pods", 2, 15)
    ]


def test_d016_ingress_routes_api_then_board():
    ing = find("Ingress", "storm")["spec"]
    assert ing["ingressClassName"] == "traefik"
    routes = {p["path"]: p["backend"]["service"]["name"] for p in ing["rules"][0]["http"]["paths"]}
    assert routes == {"/api": "storm-api", "/": "storm-board"}


def _tf_default(variable: str) -> str:
    import re

    text = (K8S.parent / "infra" / "variables.tf").read_text(encoding="utf-8")
    block = re.search(r'variable "' + variable + r'" \{(.*?)\n\}', text, re.S).group(1)
    return re.search(r'default\s*=\s*"([^"]*)"', block).group(1)


def test_d049_d050_board_region_and_instance_type_match_terraform():
    env = env_of(container(find("Deployment", "storm-board")))
    assert env["AWS_REGION"]["value"] == _tf_default("region")
    assert env["INSTANCE_TYPE"]["value"] == _tf_default("instance_type")


def test_board_and_api_share_the_tap_constants():
    board = env_of(container(find("Deployment", "storm-board")))
    api = env_of(container(find("Deployment", "storm-api")))
    for name in ("WORK_MS", "HEAVY_MULT"):
        assert board[name]["value"] == api[name]["value"], name


def test_d_069_server_reserve_holds_room_for_the_control_plane():
    d = find("Deployment", "server-reserve")
    pod = d["spec"]["template"]["spec"]
    c = container(d)
    assert pod["nodeSelector"] == {"node-role.kubernetes.io/control-plane": "true"}
    assert pod["automountServiceAccountToken"] is False
    assert c["resources"]["requests"] == c["resources"]["limits"]
    assert c["resources"]["requests"] == {"cpu": "400m", "memory": "800Mi"}
    sc = c["securityContext"]
    assert sc["runAsNonRoot"] and sc["readOnlyRootFilesystem"]
    assert sc["capabilities"]["drop"] == ["ALL"] and sc["allowPrivilegeEscalation"] is False


def test_d_070_api_pod_keeps_serving_while_the_router_drops_it():
    d = find("Deployment", "storm-api")
    pause = container(d)["lifecycle"]["preStop"]["sleep"]["seconds"]
    assert pause >= 5
    assert d["spec"]["template"]["spec"]["terminationGracePeriodSeconds"] > pause


@pytest.mark.parametrize("name", ["redis", "storm-board"])
def test_d_071_game_state_runs_on_the_server_not_on_a_worker(name):
    pod = find("Deployment", name)["spec"]["template"]["spec"]
    assert pod["nodeSelector"] == {"node-role.kubernetes.io/control-plane": "true"}


def test_d_073_traefik_trusts_only_private_hops_for_forwarded_headers():
    doc = yaml.safe_load((K8S / "system" / "traefik-config.yaml").read_text(encoding="utf-8"))
    assert (doc["kind"], doc["metadata"]["name"], doc["metadata"]["namespace"]) == (
        "HelmChartConfig",
        "traefik",
        "kube-system",
    )
    values = yaml.safe_load(doc["spec"]["valuesContent"])
    assert values["ports"]["web"]["forwardedHeaders"]["trustedIPs"] == ["10.0.0.0/8"]
    assert "insecure" not in values["ports"]["web"]["forwardedHeaders"]
