---
paths:
  - "k8s/**"
---
# Kubernetes manifest rules

- The API Deployment has no `replicas:` field; the HPA owns the count.
- The board Deployment is exactly one replica.
- Every container: requests, limits, readiness and liveness probes, `runAsNonRoot`, uid 10001, read-only root filesystem, `capabilities.drop: [ALL]`.
- Probe numbers follow D-036; HPA behaviour follows D-035. Change them only through a decision record.
- Placeholders (`YOUR_DOCKERHUB_USER`, `REPLACE_WITH_RESULTS_BUCKET`) are filled from the human's answers or Terraform output; never invented.
- The host key lives only in the Secret `storm-secrets` (key `host-key`), created by a command, never in a file.
- Validate with `kubernetes-validate --strict -k 1.31.0 k8s/*.yaml`.
