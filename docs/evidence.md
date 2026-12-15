# Evidence index and hand-in checklist (PRD H.1, H.4, H.8)

Status: nothing is collected yet. Put files in `evidence/` (git-ignored), named with the id. Track have, missing or n/a in the `plan.md` evidence tracker. Commands that change AWS or the cluster are typed by the human (see `docs/ops/runbook.md`).

## Redaction rule (the repository is public, D-048)
Before a file leaves the laptop (report, video, hand-in) blur or cut: AWS account id and ARNs containing it, access keys and session tokens, the host key and any `?key=` URL, `.pem`, state, tfvars or kubeconfig contents, public and private IP addresses, the bucket name, instance ids, email addresses, and local paths containing a person's name. Below, "standard" means this list. Do not commit anything from `evidence/`.

## E-01 to E-21
| ID | Evidence | Command or source | File name | Redact |
|---|---|---|---|---|
| E-01 | Terraform plan summary (27 to add) | `terraform -chdir=infra plan -out tfplan` | `E-01-plan.png` | standard; `my_ip_cidr` |
| E-02 | Terraform outputs | `terraform -chdir=infra output` | `E-02-outputs.png` | standard; the kubeconfig and ssh lines |
| E-03 | Nodes ready | `kubectl get nodes -o wide` | `E-03-nodes.png` | IPs, node names with instance ids |
| E-04 | Pods spread over nodes | `kubectl -n storm get pods -o wide` | `E-04-pods.png` | IPs, instance ids |
| E-05 | Budget alarm | Console, Billing, Budgets | `E-05-budget.png` | account id, email |
| E-06 | ALB target health | `aws elbv2 describe-target-health --target-group-arn <TG_ARN>` | `E-06-targets.png` | ARN, instance ids |
| E-07 | Board: lobby, battle, Pending pods, over | Browser screenshots | `E-07-lobby.png`, `E-07-battle.png`, `E-07-pending.png`, `E-07-over.png` | address bar (host key), host bar, QR or URL if it should not be reused |
| E-08 | HPA decisions | `kubectl -n storm describe hpa storm-api` | `E-08-hpa.txt` | standard |
| E-09 | ASG activity: new machine | `aws autoscaling describe-scaling-activities --auto-scaling-group-name <ASG> --max-items 10` | `E-09-asg.txt` | ARNs, instance ids |
| E-10 | CloudWatch alarm for target tracking | Console, CloudWatch, alarms starting `TargetTracking` | `E-10-alarm.png` | account id |
| E-11 | Saved round JSON and graph | `aws s3 cp "s3://<BUCKET>/results/<FILE>.json" results/` then `python tools/results_graph.py results/<FILE>.json --out evidence/E-11-p95.png` | `E-11-round.json` (copy), `E-11-p95.png` | bucket name; player names in the JSON (replace real names) |
| E-12 | Proof 1: S3 least privilege | Runbook section 8, proof 1, and a successful host Save | `E-12-s3.png` | ARN, account id, bucket name, host key |
| E-13 | Proof 2: NetworkPolicy | Runbook section 8, proof 2 | `E-13-netpol.png` | standard |
| E-14 | Proof 3: host key 403 | `curl -X POST "<ALB>/host/start?key=wrong"` | `E-14-403.png` | never show the real key |
| E-15 | Security group rules | `aws ec2 describe-security-groups --filters "Name=tag:Project,Values=<PROJECT_NAME>"` | `E-15-sg.png` | the operator `/32`, owner id |
| E-16 | IAM policy as code | `infra/main.tf`, the role policy | `E-16-iam.png` | none expected (no literal ids in the file) |
| E-17 | Test run | `.\.venv\Scripts\python.exe -m pytest -q` and `bash scripts/verify.sh` | `E-17-tests.txt` | user name in paths; keep skipped checks visible |
| E-18 | Rehearsal table | `plan.md` Rehearsal log | `E-18-rehearsal.png` | real names |
| E-19 | Destroy output and empty lists | `terraform -chdir=infra destroy`, then runbook section 9 checks | `E-19-destroy.txt` | standard |
| E-20 | Demo video | OBS export (`docs/video-script.md`) | `E-20-demo.mp4` | checked frame by frame where terminals show |
| E-21 | Cost evidence | Billing page a day later | `E-21-cost.png` | account id, email, payment details |

## Hand-in checklist (PRD H.1)
- [ ] Source code: repository with services, tools, Terraform, manifests, PRD and kit
- [ ] Working demo: live round with real phones on AWS, or the recorded fallback
- [ ] Demo video, about 7 minutes, labeled bots, security proofs, teardown
- [ ] Report (`docs/report/outline.md`), only measured numbers
- [ ] Evidence pack E-01 to E-21, redacted, sent outside the public repository
- [ ] Viva readiness: both students answer the 16 questions (`docs/viva.md`)

## After the demo (PRD H.8 and T-093)
- [ ] Results downloaded, screenshots saved, recording stopped
- [ ] `terraform destroy`, empty-list checks, `infra/kubeconfig.yaml` deleted
- [ ] `plan.md` Measurements and evidence tracker updated
- [ ] Any key ever shown on screen rotated or deleted (host key, AWS keys)
- [ ] `git ls-files` shows no `.pem`, state, tfvars, kubeconfig or `.env`; `bash scripts/check_secrets.sh` passes
- [ ] Repository visibility is what was intended (public, D-048)
