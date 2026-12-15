# 14. Kubernetes design

Reference manifests are the files in `k8s/` of the kit, listed in Appendix A (validated against Kubernetes 1.31 with `kubernetes-validate`; never applied to a live cluster). This chapter gives the reasoning behind each setting so Claude Code can change one safely.

## 14.1 Cluster facts

| Fact | Value |
|---|---|
| Distribution | k3s, stable channel, one server (control plane plus workloads) and 1 to 3 agents |
| Bundled | Traefik ingress, ServiceLB (`svclb`), metrics-server, CoreDNS, local-path storage, NetworkPolicy enforcement (embedded kube-router) |
| Namespace | `storm` (all application objects) |
| Node names | `storm-server`, `agent-<ec2-instance-id>` |
| Node capacity | 2 vCPU and 4 GiB each (`t3.medium`); about 1.8 vCPU usable per node after system pods |
| Access | kubectl from the operator laptop to `https://<server public ip>:6443`, restricted by security group |

## 14.2 Object inventory

| File | Object(s) | Notes |
|---|---|---|
| `00-namespace.yaml` | Namespace `storm` | Deleting it removes the app |
| `10-redis.yaml` | Deployment `redis`, Service `redis` | `redis:7-alpine`, args `--save "" --appendonly no`, requests 100m/64Mi, limits 500m/256Mi, readiness `redis-cli ping` every 5 s, no token mounted |
| `20-api.yaml` | Deployment `storm-api`, Service `storm-api` | See 14.3 |
| `30-hpa.yaml` | HorizontalPodAutoscaler `storm-api` | See 14.4 |
| `40-board.yaml` | ServiceAccount `storm-board`, Role and RoleBinding `storm-board-reader`, ClusterRole and ClusterRoleBinding `storm-board-nodes`, Deployment `storm-board`, Service `storm-board` | See 14.5 |
| `50-ingress.yaml` | Ingress `storm` (class `traefik`) | `/api` to `storm-api:80`, `/` to `storm-board:80` |
| `60-networkpolicy.yaml` | NetworkPolicy `redis-allow-app-only` | Only pods with `app` in (`storm-api`, `storm-board`) reach Redis on 6379 |
| (command) | Secret `storm-secrets` key `host-key` | Created with `kubectl create secret generic`, never stored in a file |

## 14.3 `storm-api` Deployment

| Field | Value | Reason |
|---|---|---|
| `replicas` | **absent** | The HPA owns the count; re-applying the file must not reset it (FR-K-03) |
| Image | `YOUR_DOCKERHUB_USER/storm-api:1.0`, `imagePullPolicy: IfNotPresent` | Replace the placeholder with the Docker Hub user; new code needs a new tag |
| Port | 8000 (Service port 80 maps to it) | |
| Env | `REDIS_URL=redis://redis:6379/0`, `WORK_MS=50`, `HEAVY_MULT=5`, `RATE_LIMIT=12`, `POWER_SECONDS=10`, `POD_NAME` and `NODE_NAME` from the downward API | |
| Resources | requests 250m CPU and 96Mi; limits 500m and 192Mi | The HPA computes percent of the **request**. A small request lets five players trigger scaling; the limit caps one pod |
| Readiness | `GET /api/health`, period 5 s, timeout 3 s, failure threshold 3 | Removes a pod from the Service after 15 s of failure |
| Liveness | `GET /api/health`, initial delay 10 s, period 10 s, timeout 5 s, failure threshold 6 | Generous so a busy pod is not killed in the middle of a battle (D-036) |
| Security context | `runAsNonRoot`, uid 10001, no privilege escalation, read-only root filesystem, drop ALL capabilities | FR-K-12 |
| Volumes | `emptyDir` (32Mi) mounted at `/tmp` | Python needs a writable temp dir |
| Service account token | `automountServiceAccountToken: false` | The API never talks to Kubernetes |
| Termination grace | 10 s | Fast scale-in |
| Topology spread | `maxSkew 1`, key `kubernetes.io/hostname`, `ScheduleAnyway` | Both node columns fill on the board; `ScheduleAnyway` never blocks scheduling |

## 14.4 HorizontalPodAutoscaler

| Field | Value | Reason |
|---|---|---|
| API | `autoscaling/v2` | Required for `behavior` |
| Target | Deployment `storm-api` | |
| Replicas | min 2, max 10 | Two pods at idle show a cluster; ten fit the two nodes (about 3.6 vCPU) |
| Metric | Resource CPU, `Utilization`, average 50 percent | Relative to the 250m request |
| Scale-up | Stabilization 0 s; policies: 100 percent or 4 pods per 15 s, `selectPolicy: Max` | React at once, double or add four |
| Scale-down | Stabilization 60 s; 2 pods per 15 s | Default is 300 s; shortened so the demo shows scale-in, long enough to avoid flapping |
| Tolerance | Default 10 percent (no action between 45 and 55 percent) | Not changed |

The formula, restated: `desired = ceil(current replicas x current utilization / target)`. With two pods at 150 percent the HPA asks for six.

## 14.5 `storm-board` Deployment and RBAC

| Object | Rules |
|---|---|
| ServiceAccount `storm-board` | Token mounted (the board needs the API) |
| Role `storm-board-reader` (namespace `storm`) | `pods`: get, list, watch; `horizontalpodautoscalers` (group `autoscaling`): get, list |
| RoleBinding | Binds the Role to the ServiceAccount |
| ClusterRole `storm-board-nodes` | `nodes`: get, list (D-041) |
| ClusterRoleBinding | Binds it to the ServiceAccount |
| Deployment | `replicas: 1` (holds the clock in memory), requests 100m/128Mi, limits 500m/256Mi, probes on `/healthz`, same security context as the API, env per Appendix C, `HOST_KEY` from the Secret (`secretKeyRef`), `RESULTS_BUCKET` and `AWS_REGION` set by hand from Terraform output |

Proof commands for the examiner:

```
kubectl auth can-i list pods  -n storm --as=system:serviceaccount:storm:storm-board   # yes
kubectl auth can-i list nodes --as=system:serviceaccount:storm:storm-board            # yes
kubectl auth can-i get secrets -n storm --as=system:serviceaccount:storm:storm-board  # no
kubectl auth can-i delete pods -n storm --as=system:serviceaccount:storm:storm-board  # no
```

## 14.6 Ingress and traffic

Traefik is installed by k3s and listens through the `svclb` pods on port 80 of every node. The Ingress has two prefix rules. Anything not matching `/api` goes to the board, including `/events`. Traefik streams Server-Sent Events without special annotations; the board sends a keep-alive comment every 15 seconds, well inside the ALB's 120 s idle timeout. Test TC-K-09 curls `/events` through the ALB to confirm chunks arrive about four times per second.

One Traefik pod serves the whole cluster. At the finale's 200 to 250 requests per second this is far below its capacity, but its node must not be starved: Traefik's pod runs in `kube-system` with no special priority. If the board shows rising latency with idle API pods, check Traefik CPU first.

## 14.7 Scheduling and capacity

| Quantity | Value |
|---|---|
| Allocatable CPU per node | about 1.8 vCPU after k3s, Traefik, metrics-server, CoreDNS and svclb |
| Requests on node 1 (server) | Redis 100m, board 100m, k3s system pods; remaining about 1.4 vCPU for API pods |
| API pods per node by request | about 5 per node at 250m (so 10 across two nodes) |
| Pending pods | Appear when requests exceed allocatable; this is the signal for the machine loop |
| Pods the HPA may want | up to 10 (default) or 20 (finale) |

With a third and fourth node the HPA's 20 pods fit: that is the finale's payoff. If instance limits cap the ASG at 2 workers (Learner Lab), set the HPA max to 15 for the finale and say so.

## 14.8 Node lifecycle

| Event | Kubernetes effect | Operator action |
|---|---|---|
| Worker added by ASG | New `Node` becomes Ready 1 to 2 minutes after boot; the scheduler places Pending pods | None |
| Worker removed by ASG | `Node` stays `NotReady`; pods on it are evicted after about 5 minutes (or sooner on instance termination) | `kubectl delete node <name>` |
| Server reboots | Control plane unreachable until it returns; kubeconfig certificate stays valid only if the public IP is unchanged | Do not stop and start; see section 13.10 |

## 14.9 Deployment procedure

```
kubectl apply -f k8s/00-namespace.yaml
kubectl -n storm create secret generic storm-secrets --from-literal=host-key=<long random word>
kubectl apply -f k8s/                          # includes the placeholder-free manifests
kubectl -n storm get pods -o wide -w           # Ctrl+C when all are Running and READY 1/1
kubectl -n storm get hpa                       # targets become a percentage within 1-2 minutes
kubectl -n storm get ingress
```

Placeholders in the manifests: `YOUR_DOCKERHUB_USER` (two files), `REPLACE_WITH_RESULTS_BUCKET` and the region value `AWS_REGION` (board manifest). `grep -n "YOUR_\|REPLACE_" k8s/*.yaml` must print nothing before deploying (TC-K-01).

## 14.10 Rollouts and changes

| Change | How | Side effect |
|---|---|---|
| New API code | Push image tag `1.1`, edit the manifest, `kubectl apply` | Rolling update, about 20 s |
| Tune `WORK_MS` live | `kubectl -n storm set env deployment/storm-api WORK_MS=70`, then edit the YAML so the next apply does not undo it | Restarts API pods |
| Tune board thresholds | `kubectl -n storm set env deployment/storm-board THRESHOLD_MS=400` | Restarts the board: the round resets, players stay |
| HPA limits | Edit `30-hpa.yaml`, `kubectl apply -f k8s/30-hpa.yaml` | Immediate |
| Finale HPA limit | `kubectl -n storm patch hpa storm-api --type merge -p '{"spec":{"maxReplicas":20}}'` (on Windows edit the file and apply) | Revert after |
