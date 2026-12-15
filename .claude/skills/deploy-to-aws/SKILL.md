---
name: deploy-to-aws
description: Guide the human through the first build and deploy on AWS (apply, kubeconfig, images, Secret, manifests, checks). Only when the human invokes it. Never runs apply by itself.
disable-model-invocation: true
---
# Deploy to AWS (human-run, agent-guided)

Read: `docs/prd/13-infrastructure.md` (13.5 to 13.10), `14-kubernetes.md` (14.6), `17-observability-ops.md` (17.3, 17.4).

Walk through these steps one at a time. For each, show the exact command, say what it changes and what it costs, and wait for the human to run it and paste the result (with secrets removed). Do not run any command that changes AWS or the cluster yourself unless the human says yes to that exact command.

1. Preconditions: `aws sts get-caller-identity` shows the right account; budget alarm exists; `terraform.tfvars` filled by the human; images pushed for `linux/amd64`.
2. `terraform init`, `plan` (expect 27 adds), `apply`. Wait 2 to 3 minutes for k3s.
3. Create `kubeconfig.yaml` with the output command; `kubectl get nodes` shows `storm-server` and one `agent-i-...`.
4. Fill placeholders in `k8s/` from `terraform output` and the human's image name. Create the Secret with a generated key; do not display the key.
5. `kubectl apply -f k8s/`; wait for pods `1/1 Running`.
6. Pin the ASG: `aws autoscaling update-auto-scaling-group --auto-scaling-group-name <asg> --max-size 1`.
7. Check each layer from outside in with the curl sequence of chapter 17.3, then play a smoke round with two bots.
8. Record results in `plan.md`; update T-041 and T-050.

If a step fails, use the troubleshooting tables in chapter 17.4. Ask before changing anything not listed here.
