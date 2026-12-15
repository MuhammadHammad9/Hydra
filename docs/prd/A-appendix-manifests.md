# Appendix A. Reference Kubernetes manifests

These seven files are the reference for `k8s/`. They were validated against the Kubernetes 1.31 schemas with `kubernetes-validate --strict` (15 objects) and never applied to a live cluster **[D]**. Two placeholders must be replaced before applying: the image name (`YOUR_DOCKERHUB_USER`) and the bucket name (`REPLACE_WITH_RESULTS_BUCKET`). The board's `AWS_REGION` and `COST_PER_HOUR` must match the region in `terraform.tfvars`. Claude Code must never invent values for them; it asks the operator or reads the Terraform output.

Apply order: create the Secret first, then `kubectl apply -f k8s/` (files are numbered so a plain directory apply works).

```bash
kubectl create namespace storm --dry-run=client -o yaml | kubectl apply -f -
kubectl -n storm create secret generic storm-secrets --from-literal=host-key="$(openssl rand -hex 8)"
kubectl apply -f k8s/
kubectl -n storm get pods -w
```

## A.0 Object inventory

| File | Kind and name | Key settings |
|---|---|---|
| `00-namespace.yaml` | Namespace `storm` | Holds everything |
| `10-redis.yaml` | Deployment `redis`, Service `redis` | `redis:7-alpine`, 1 replica, no volume, non-root, probes, 6379 |
| `20-api.yaml` | Deployment `storm-api`, Service `storm-api` | No `replicas:`; request 250m / limit 500m CPU; readiness 5 s / 3 s / 3; liveness 10 s init, 10 s, 5 s, 6; downward API `POD_NAME`, `NODE_NAME`; uid 10001, read-only root, `/tmp` emptyDir |
| `30-hpa.yaml` | HorizontalPodAutoscaler `storm-api` (v2) | min 2, max 10, 50 percent CPU; scale-up window 0, Max(100 percent, 4 pods) per 15 s; scale-down window 60 s, 2 pods per 15 s |
| `40-board.yaml` | ServiceAccount, Role `storm-board-reader`, RoleBinding | Pods get, list, watch; HPAs get, list (namespace `storm`) |
| `40-board.yaml` | ClusterRole and ClusterRoleBinding `storm-board-nodes` | Nodes get, list (D-041) |
| `40-board.yaml` | Deployment `storm-board`, Service `storm-board` | 1 replica; request 100m / limit 500m CPU; env per Appendix C; `HOST_KEY` from Secret `storm-secrets`; `/healthz` probes; same security context |
| `50-ingress.yaml` | Ingress `storm` | `/api` to `storm-api`, `/` to `storm-board` (Traefik) |
| `60-networkpolicy.yaml` | NetworkPolicy `redis-allow-app-only` | Redis ingress only from pods labeled `app=storm-api` or `app=storm-board` |

The Secret `storm-secrets` is not a file; it is created by the command above.

## A.1 Namespace

File `k8s/00-namespace.yaml`.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: storm
```

## A.2 Redis

File `k8s/10-redis.yaml`.

```yaml
# Redis: the shared scoreboard and the event bus (pub/sub) between API pods and the board.
# No persistence: a round lasts 150 seconds, nothing needs to survive a restart.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: redis
  namespace: storm
  labels: { app: redis }
spec:
  replicas: 1
  selector:
    matchLabels: { app: redis }
  template:
    metadata:
      labels: { app: redis }
    spec:
      automountServiceAccountToken: false
      containers:
        - name: redis
          image: redis:7-alpine
          args: ["--save", "", "--appendonly", "no"]
          ports:
            - containerPort: 6379
          resources:
            requests: { cpu: 100m, memory: 64Mi }
            limits: { cpu: 500m, memory: 256Mi }
          readinessProbe:
            exec: { command: ["redis-cli", "ping"] }
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: redis
  namespace: storm
spec:
  selector: { app: redis }
  ports:
    - port: 6379
      targetPort: 6379
```

## A.3 API Deployment and Service

File `k8s/20-api.yaml`.

```yaml
# storm-api: the pods the players attack. Each /api/fire burns CPU on purpose.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storm-api
  namespace: storm
  labels: { app: storm-api }
spec:
  # No "replicas:" here on purpose. The HPA owns the replica count;
  # re-applying this file must not reset it.
  selector:
    matchLabels: { app: storm-api }
  template:
    metadata:
      labels: { app: storm-api }
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 10
      # Spread pods over both nodes, so the board shows two busy columns.
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels: { app: storm-api }
      containers:
        - name: api
          image: YOUR_DOCKERHUB_USER/storm-api:1.0   # <-- change to your image
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8000
          env:
            - name: REDIS_URL
              value: redis://redis:6379/0
            - name: WORK_MS          # CPU milliseconds burned per tap
              value: "50"
            - name: HEAVY_MULT       # power-up makes each tap this many times heavier
              value: "5"
            - name: RATE_LIMIT       # max taps per second per player
              value: "12"
            - name: POWER_SECONDS
              value: "10"
            - name: POD_NAME         # downward API: the pod tells the board who served the tap
              valueFrom: { fieldRef: { fieldPath: metadata.name } }
            - name: NODE_NAME
              valueFrom: { fieldRef: { fieldPath: spec.nodeName } }
          resources:
            requests: { cpu: 250m, memory: 96Mi }   # the HPA computes % against this request
            limits: { cpu: 500m, memory: 192Mi }
          readinessProbe:
            httpGet: { path: /api/health, port: 8000 }
            periodSeconds: 5
            timeoutSeconds: 3
            failureThreshold: 3
          livenessProbe:            # generous, so a busy pod is not killed mid-battle
            httpGet: { path: /api/health, port: 8000 }
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 5
            failureThreshold: 6
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities: { drop: ["ALL"] }
          volumeMounts:
            - { name: tmp, mountPath: /tmp }   # writable scratch space; the rest of the disk is read-only
      volumes:
        - name: tmp
          emptyDir: { sizeLimit: 32Mi }
---
apiVersion: v1
kind: Service
metadata:
  name: storm-api
  namespace: storm
spec:
  selector: { app: storm-api }
  ports:
    - port: 80
      targetPort: 8000
```

## A.4 HorizontalPodAutoscaler

File `k8s/30-hpa.yaml`.

```yaml
# The autoscaler the players are fighting. Target: average CPU 50% of the 250m request.
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: storm-api
  namespace: storm
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: storm-api
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0      # react at once (the default is also 0)
      selectPolicy: Max
      policies:
        - { type: Percent, value: 100, periodSeconds: 15 }   # double, or
        - { type: Pods, value: 4, periodSeconds: 15 }        # add 4, whichever is more
    scaleDown:
      stabilizationWindowSeconds: 60     # default is 300 s; shortened so the demo shows scale-in
      policies:
        - { type: Pods, value: 2, periodSeconds: 15 }
```

## A.5 Board: ServiceAccount, RBAC, Deployment, Service

File `k8s/40-board.yaml`.

```yaml
# storm-board: serves the phone page (/play), the projector page (/board) and the live stream (/events).
# It reads pods, the HPA and nodes through the Kubernetes API, so it needs a ServiceAccount with a small Role and a read-only ClusterRole for nodes.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: storm-board
  namespace: storm
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: storm-board-reader
  namespace: storm
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["autoscaling"]
    resources: ["horizontalpodautoscalers"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: storm-board-reader
  namespace: storm
subjects:
  - kind: ServiceAccount
    name: storm-board
    namespace: storm
roleRef:
  kind: Role
  name: storm-board-reader
  apiGroup: rbac.authorization.k8s.io
---
# Nodes are cluster-scoped, so a namespaced Role cannot grant them (D-041).
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: storm-board-nodes
rules:
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: storm-board-nodes
subjects:
  - kind: ServiceAccount
    name: storm-board
    namespace: storm
roleRef:
  kind: ClusterRole
  name: storm-board-nodes
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storm-board
  namespace: storm
  labels: { app: storm-board }
spec:
  replicas: 1          # exactly one: it holds the round timer and the event history in memory
  selector:
    matchLabels: { app: storm-board }
  template:
    metadata:
      labels: { app: storm-board }
    spec:
      serviceAccountName: storm-board
      containers:
        - name: board
          image: YOUR_DOCKERHUB_USER/storm-board:1.0   # <-- change to your image
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8000
          env:
            - name: REDIS_URL
              value: redis://redis:6379/0
            - name: K8S_MODE
              value: "on"
            - name: NAMESPACE
              value: storm
            - name: RESULTS_BUCKET              # <-- paste: terraform output -raw results_bucket
              value: "REPLACE_WITH_RESULTS_BUCKET"
            - name: AWS_REGION                  # <-- same region as terraform.tfvars
              value: "us-east-1"
            - name: COST_PER_HOUR
              value: "0.14"
            - name: ROUND_SECONDS
              value: "150"
            - name: GRACE_SECONDS
              value: "45"
            - name: BREACH_SECONDS
              value: "20"
            - name: THRESHOLD_MS
              value: "500"
            - name: HOST_KEY                    # from the Secret you create with kubectl
              valueFrom:
                secretKeyRef: { name: storm-secrets, key: host-key }
          resources:
            requests: { cpu: 100m, memory: 128Mi }
            limits: { cpu: 500m, memory: 256Mi }
          readinessProbe:
            httpGet: { path: /healthz, port: 8000 }
            periodSeconds: 5
          livenessProbe:
            httpGet: { path: /healthz, port: 8000 }
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 5
            failureThreshold: 6
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities: { drop: ["ALL"] }
          volumeMounts:
            - { name: tmp, mountPath: /tmp }   # writable scratch space; the rest of the disk is read-only
      volumes:
        - name: tmp
          emptyDir: { sizeLimit: 32Mi }
---
apiVersion: v1
kind: Service
metadata:
  name: storm-board
  namespace: storm
spec:
  selector: { app: storm-board }
  ports:
    - port: 80
      targetPort: 8000
```

## A.6 Ingress

File `k8s/50-ingress.yaml`.

```yaml
# k3s ships the Traefik ingress controller. ALB -> node port 80 -> Traefik -> these Services.
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: storm
  namespace: storm
spec:
  ingressClassName: traefik
  rules:
    - http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service: { name: storm-api, port: { number: 80 } }
          - path: /
            pathType: Prefix
            backend:
              service: { name: storm-board, port: { number: 80 } }
```

## A.7 NetworkPolicy

File `k8s/60-networkpolicy.yaml`.

```yaml
# Only the API and board pods may talk to Redis. Anything else in the cluster is blocked.
# k3s enforces NetworkPolicy out of the box (embedded kube-router).
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: redis-allow-app-only
  namespace: storm
spec:
  podSelector:
    matchLabels: { app: redis }
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - podSelector:
            matchExpressions:
              - { key: app, operator: In, values: ["storm-api", "storm-board"] }
      ports:
        - port: 6379
          protocol: TCP
```

## A.8 Notes for changes

- The API Deployment has **no** `replicas:` field. The HPA owns the count; a `replicas:` line would reset it at every `kubectl apply`.
- The board must stay at one replica (D-010).
- Changing a probe value requires reading D-036 first.
- A change to the board's rights needs a decision record (D-026, D-041).
- After editing a manifest run `kubernetes-validate --strict -k 1.31.0 k8s/*.yaml` (the tool is installed with `pip install kubernetes-validate`).
