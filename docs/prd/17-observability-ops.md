# 17. Observability, operations and cost

## 17.1 What can be observed

| Signal | Where | How to read it |
|---|---|---|
| Game and cluster state | The board | Browser on `/board` |
| Pod and HPA state | Kubernetes | `kubectl -n storm get pods -o wide -w`, `get hpa -w`, `top pods` |
| Why a pod is Pending or restarting | Kubernetes events | `kubectl -n storm describe pod <name>` (Events at the bottom) |
| HPA decisions | Kubernetes events | `kubectl -n storm describe hpa storm-api` ("New size: 6; reason: cpu resource utilization above target") |
| Application logs | stdout | `kubectl -n storm logs deploy/storm-board`, `deploy/storm-api` |
| Machine scaling | ASG activity history | `aws autoscaling describe-scaling-activities --auto-scaling-group-name <asg> --max-items 3` |
| Scaling alarms | CloudWatch | Console, alarms whose names start with `TargetTracking` |
| ALB target health | ELB | `aws elbv2 describe-target-health --target-group-arn <arn>` |
| Cost so far | Board and AWS Billing | Board shows an estimate; Billing is authoritative but lags hours |
| Bootstrap logs | Node | `ssh ... "sudo tail -n 50 /var/log/tapstorm-bootstrap.log"` |

There is no Prometheus or Grafana (D-030). The board is the dashboard and the ASG history plus `describe hpa` are the report evidence. Stretch: `kube-prometheus-stack` costs memory the nodes do not have.

## 17.2 Logging rules

| Rule | Detail |
|---|---|
| Format | One line, plain text: `time level component message key=value ...` |
| Volume | API logs only start-up and errors, never one line per tap (200 taps per second would flood logs and cost CPU) |
| Secrets | Never log the host key, tokens or full URLs with `key=` |
| Correlation | Include `pod=` and `node=` in error lines |
| Levels | `INFO` start-up, `WARNING` degraded dependency, `ERROR` unexpected exception |

## 17.3 Operator runbook

### Start of session

1. Check `aws sts get-caller-identity` shows the right account.
2. Check the budget alarm exists.
3. `terraform apply`; wait 2 to 3 minutes for k3s.
4. Fetch kubeconfig; `kubectl get nodes` shows `storm-server` and one `agent-i-...` Ready.
5. Create the Secret; `kubectl apply -f k8s/`; wait for all pods `1/1 Running`.
6. Pin the ASG: `--max-size 1`.
7. Run the three curl checks (health, info, events) through the ALB.
8. Open the board; scan the QR code with one phone; play a smoke round with two bots.

### During a demo

- Keep three terminals open (HPA, pods, bots).
- Keep `terraform output board_url` and the host key ready; the host laptop uses a hotspot if the venue Wi-Fi buffers streams.
- If the board shows nothing moving: `curl -N $ALB/events`; if lines arrive in bursts the network is buffering; switch networks.
- If pods restart: `describe pod` shows "Liveness probe failed"; lower `WORK_MS` or raise `timeoutSeconds`.

### End of session

1. Download results: `aws s3 cp --recursive s3://<bucket>/results ./results`.
2. `terraform destroy`; review the plan; type `yes`.
3. Verify empty lists:

```
aws ec2 describe-instances --filters "Name=tag:Project,Values=<project>" "Name=instance-state-name,Values=running" --query "Reservations[].Instances[].InstanceId"
aws elbv2 describe-load-balancers --query "LoadBalancers[].LoadBalancerName"
```

4. Delete `kubeconfig.yaml`.

## 17.4 Troubleshooting matrix

Work from the outside in: is the cloud resource there, is Kubernetes healthy, is the pod healthy, is the app answering.

### Terraform and AWS

| Symptom | Likely cause | Fix |
|---|---|---|
| "No valid credential sources found" | Terraform cannot see your login | `aws sts get-caller-identity`; then `aws configure` or export credentials |
| `UnauthorizedOperation` or `AccessDenied` on `iam:CreateRole` | Learner Lab or limited account | Set `existing_instance_profile` and apply again |
| Unsupported instance type or zone | The region lacks `t3.medium` in a zone | Zone lookup normally prevents it; else `instance_type = "t3a.medium"` |
| `BucketAlreadyExists` | Name clash | `terraform apply` again (new suffix) |
| Key pair or security group already exists | Same `project_name` in a shared account | More unique `project_name` |
| `terraform destroy` hangs on the internet gateway or subnets | ALB network interfaces still releasing | Wait 2 to 3 minutes and run again |
| Service-linked role error for Auto Scaling | Account cannot create `AWSServiceRoleForAutoScaling` | Account owner runs `aws iam create-service-linked-role --aws-service-name autoscaling.amazonaws.com` once |

### SSH and kubectl

| Symptom | Likely cause | Fix |
|---|---|---|
| SSH `UNPROTECTED PRIVATE KEY FILE` (Windows) | Key readable by others | `icacls .\<key>.pem /inheritance:r /grant:r "$($env:USERNAME):(R)"` |
| SSH or kubectl times out | Public IP changed | Update `my_ip_cidr`; `terraform apply` (seconds) |
| `x509: certificate is valid for ..., not ...` | Server public IP changed | Section 13.10 |
| Only `storm-server` in `get nodes` after 5 minutes | Worker failed to join | SSH to the worker and read `/var/log/tapstorm-bootstrap.log` |
| `kubectl top` says metrics not available | metrics-server still starting | Wait 1 to 2 minutes |

### Pods and the app

| Symptom | Likely cause | Fix |
|---|---|---|
| `ImagePullBackOff` | Wrong name, placeholder left, private repo | Check the image line; make the repo public |
| `CrashLoopBackOff` with "exec format error" | ARM image on x86 nodes | Rebuild with `--platform linux/amd64`, new tag |
| `CreateContainerConfigError` on the board | Secret missing | Create `storm-secrets` |
| API pods restart in battle | Liveness failing under load | Raise `timeoutSeconds` or lower `WORK_MS` |
| Pods Pending in a normal round | Out of CPU for requests | `maxReplicas` 8 or request 200m |
| HPA shows `<unknown>/50%` | No metrics yet or no requests set | Wait 2 minutes; `kubectl top pods -n storm` |
| ALB 503 | No healthy targets | Check pods and target health; `/api/health` must be 200 through Traefik |
| ALB 502 or 504 | Traefik reached no working pod | `kubectl -n storm get endpoints`; logs |
| Plain-text `404 page not found` | Traefik: Ingress missing | `kubectl -n storm get ingress`; re-apply `50-ingress.yaml` |
| Board shows no pods | RBAC or ServiceAccount | `kubectl auth can-i list pods -n storm --as=system:serviceaccount:storm:storm-board` |
| Board loads but nothing moves | Stream blocked or buffered | `curl -N $ALB/events`; hotspot |
| QR shows the wrong address | Proxy peculiarity | Set `PUBLIC_URL` on the board |
| Many 429 responses | Per-player limit working | Normal when hammering |
| Phone shows join form again | Host reset players | Join again |
| Save: 400 | `RESULTS_BUCKET` empty | Fix env, apply |
| Save: `AccessDenied` | Wrong bucket or region, or hop limit 1 | Compare with `terraform output results_bucket`; check IMDS settings |

### Auto Scaling Group

| Symptom | Likely cause | Fix |
|---|---|---|
| Workers keep being terminated | Health check type ELB | Use `EC2` (D-014) |
| No new machine in the finale | Max still 1, CPU below 60 percent for under 3 minutes, monitoring off | `describe-scaling-activities`; raise max; check alarms |
| New machine runs but is not in `get nodes` | User data failed | Read the bootstrap log |
| `agent-i-...` stuck NotReady | Removed by the ASG | `kubectl delete node <name>` |
| Launch fails in Learner Lab | Instance limit | `max_size = 2`; read the activity history |
| Game easier between rounds | Extra worker still running | Pin `--max-size 1` |

## 17.5 Cost model

| Item | us-east-1 per hour | ap-south-1 per hour | Notes |
|---|---|---|---|
| 2 x `t3.medium` | $0.083 | $0.090 | $0.0416 and $0.0448 each (list prices; not re-checked while writing this PRD) |
| Application Load Balancer | about $0.025 | about $0.025 | Hourly fee plus a small capacity-unit charge |
| 4 public IPv4 addresses | $0.020 | $0.020 | $0.005 each: 2 nodes and 2 for the ALB |
| 2 x 20 GB gp3 | about $0.005 | about $0.005 | |
| S3 and transfer | under $0.01 | under $0.01 | Tiny files |
| **Total, 1 worker** | **about $0.14** | **about $0.15** | |
| Each extra worker | about $0.047 | about $0.05 | Instance plus its public IP |
| Total at 3 workers | about $0.24 | about $0.25 | Finale ceiling |
| Hidden extra | up to about $0.15 per hour of sustained battles | same | `t3` unlimited mode: $0.05 per vCPU-hour above baseline |

Planning figures: 10 hours cost about $1.50 to $2; a forgotten week about $24. Prices must be re-checked on the AWS pricing pages before the first apply because they change.

## 17.6 Cost controls

1. Budget alarm at $5 before the first apply (NFR-CO-02).
2. `terraform destroy` at the end of every session, with the empty-list verification.
3. No stop and start of instances.
4. ASG `max_size` 3 and pinned to 1 during normal games.
5. Image pulls from Docker Hub are free; no ECR or NAT charges exist.
6. Learner Lab: destroy before the lab session ends, because stopped instances still consume budget through other resources.
