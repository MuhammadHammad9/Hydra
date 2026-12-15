---
name: k8s-manifests
description: Create, change or review the Kubernetes manifests under k8s/ and the Secret instructions. Use for tasks T-040 to T-042.
---
# Kubernetes manifests

Read first: `docs/prd/14-kubernetes.md`, `15-scaling-capacity.md` (15.1, 15.2), Appendix A, and the files already in `k8s/`.

Steps:

1. Edit manifests following `.claude/rules/kubernetes.md`.
2. Run `kubernetes-validate --strict -k 1.31.0 k8s/*.yaml`. Fix schema errors from the message, not from memory.
3. Confirm: API has no `replicas:`; board has one replica; HPA v2 min 2, max 10, 50 percent CPU, behaviour per D-035; probes per D-036; NetworkPolicy `redis-allow-app-only`; ClusterRole `storm-board-nodes`.
4. Placeholders remain until deploy time; list them for the human instead of guessing.
5. Write `k8s/secrets.md` with the Secret creation command (never the value).
6. Ask the `infra-checker` subagent to review.

Applying to a cluster is the human's step (skill `deploy-to-aws`).
