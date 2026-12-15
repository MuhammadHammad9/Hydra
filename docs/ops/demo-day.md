# Demo-day sheet (T-084, PRD H.7)

All commands are [D]: not yet run on the live stack. Full detail: `runbook.md`. **HUMAN** types every command that changes AWS or the cluster. Run from the repository root.

## Before (day before, and again on the day)

- [ ] Stack applied; rehearsal done on the demo network; server and one worker Ready.
- [ ] ASG pinned to 1; HPA max is 10.
- [ ] Host key typed on the host laptop only; hotspot ready; fallback video on the laptop; budget alarm checked; chargers.
- [ ] Spare tab `<ALB>/lite`; `curl -N <ALB>/events` shows steady chunks, not bursts.

## Set up each terminal

| Shell | Variables |
|---|---|
| bash | `export KUBECONFIG="$PWD/infra/kubeconfig.yaml"; ALB=$(terraform -chdir=infra output -raw alb_url); ASG=$(terraform -chdir=infra output -raw asg_name)` |
| PowerShell | `$env:KUBECONFIG = "$PWD\infra\kubeconfig.yaml"; $ALB = terraform -chdir=infra output -raw alb_url; $ASG = terraform -chdir=infra output -raw asg_name` |

Three terminals: `kubectl -n storm get pods -o wide -w` | `kubectl -n storm get hpa -w` | bots.

## Finale

| Step (**HUMAN**) | bash | PowerShell |
|---|---|---|
| 1. ASG max 3 | `aws autoscaling update-auto-scaling-group --auto-scaling-group-name "$ASG" --max-size 3` | `aws autoscaling update-auto-scaling-group --auto-scaling-group-name $ASG --max-size 3` |
| 2. HPA max 20 | `kubectl -n storm patch hpa storm-api --type merge -p '{"spec":{"maxReplicas":20}}'` | set `maxReplicas: 20` in `k8s/30-hpa.yaml`, then `kubectl apply -f k8s/30-hpa.yaml` |
| 3. 100 labeled bots | `python tools/bots.py --url "$ALB" --bots 100 --rate 2 --duration 600 --power --tag fin` | `python tools/bots.py --url $ALB --bots 100 --rate 2 --duration 600 --power --tag fin` |

Say "these are bots". Watch: Pending pods, then a new node (expect 5 to 6 minutes [M]): `kubectl get nodes -w`. No machine: `aws autoscaling describe-scaling-activities --auto-scaling-group-name "$ASG" --max-items 3` (PowerShell: `$ASG`).

## After the finale

| Step (**HUMAN**) | bash | PowerShell |
|---|---|---|
| HPA max 10 | `kubectl -n storm patch hpa storm-api --type merge -p '{"spec":{"maxReplicas":10}}'` | set `maxReplicas: 10` in the file, apply it |
| Pin ASG (ends extra workers) | `aws autoscaling update-auto-scaling-group --auto-scaling-group-name "$ASG" --min-size 1 --max-size 1 --desired-capacity 1` | same with `$ASG` |
| Delete stale nodes | `kubectl get nodes`, then `kubectl delete node <NAME>` | same |

## If it goes wrong

| Symptom | Do |
|---|---|
| Board frozen or bursty | switch to the hotspot; else play the fallback video |
| API pods restarting | `kubectl -n storm describe pod <NAME>`; runbook section 10 |
| Next round too easy | pin ASG to 1 |

End of session: runbook section 9 (download results, `terraform destroy`, empty-list checks).
