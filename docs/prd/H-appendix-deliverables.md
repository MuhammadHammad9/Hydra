# Appendix H. Deliverables, commands and evidence

## H.1 What must be handed in

| Deliverable | Content | Produced in |
|---|---|---|
| Source code | Repository with services, tools, Terraform, manifests, PRD, kit | M1 to M4 |
| Working demo | Live round with real phones on AWS (or the recorded fallback) | M5 to M8 |
| Demo video | About 7 minutes, labeled bots, security proofs, teardown | M8 |
| Report | Outline in H.6, figures from this PRD, measured numbers | M9 |
| Evidence pack | Items in H.4 as screenshots and files | M2 to M9 |
| Viva readiness | Both students can answer chapter 20.4 | M8 |

## H.2 Tool installation

| Tool | Windows (PowerShell) | macOS | Linux |
|---|---|---|---|
| Git | `winget install Git.Git` | `xcode-select --install` or `brew install git` | package manager |
| Python 3.12 | `winget install Python.Python.3.12` | `brew install python@3.12` | package manager |
| Docker with buildx | Docker Desktop: `winget install Docker.DockerDesktop` | Docker Desktop | Docker Engine and the buildx plugin |
| Terraform 1.5 or later | `winget install Hashicorp.Terraform` | `brew tap hashicorp/tap` then `brew install hashicorp/tap/terraform` | HashiCorp apt or yum repository |
| AWS CLI v2 | `winget install Amazon.AWSCLI` | `brew install awscli` | AWS installer |
| kubectl | `winget install Kubernetes.kubectl` | `brew install kubectl` | package manager or release binary |
| OBS Studio (video) | `winget install OBSProject.OBSStudio` | `brew install --cask obs` | package manager |
| Claude Code | Follow https://code.claude.com/docs/en/setup | same | same |

**[D]** Package identifiers were not tested on a clean machine. If one fails, use the vendor's installer page. After installing, check every tool with its version command:

```
git --version
python --version
docker --version
docker buildx version
terraform version
aws --version
kubectl version --client
```

## H.3 Build and run commands

| Step | Linux or macOS | Windows PowerShell |
|---|---|---|
| Virtual environment | `python3.12 -m venv .venv && source .venv/bin/activate` | `py -3.12 -m venv .venv; .\.venv\Scripts\Activate.ps1` |
| Install dev tools | `pip install pytest httpx fakeredis "moto[s3]" ruff pip-audit kubernetes-validate` | same command |
| Local game | `docker compose up --build` | same |
| Bots (local) | `python tools/bots.py --url http://localhost:8080 --bots 6 --duration 90` | same |
| Your public IP | `curl -4 ifconfig.me` | `curl.exe -4 ifconfig.me` |
| Build and push images | `docker buildx build --platform linux/amd64 -t USER/storm-api:1.0 --push services/api` | same (one line) |
| Terraform | `cd infra; terraform init; terraform plan -out tfplan; terraform apply tfplan` | same |
| Kubeconfig | run the `kubeconfig_linux_mac` output | run the `kubeconfig_windows` output |
| Key file permission | `chmod 600 <key>.pem` | `icacls .\<key>.pem /inheritance:r /grant:r "$($env:USERNAME):(R)"` |
| Secret | `kubectl -n storm create secret generic storm-secrets --from-literal=host-key="$(openssl rand -hex 8)"` | `kubectl -n storm create secret generic storm-secrets --from-literal=host-key=([guid]::NewGuid().ToString('N').Substring(0,16))` |
| Pin the ASG | `aws autoscaling update-auto-scaling-group --auto-scaling-group-name <asg> --max-size 1` | same |
| Finale setup | same ASG command with `--max-size 3`, and `kubectl -n storm patch hpa storm-api --type merge -p '{"spec":{"maxReplicas":20}}'` | ASG command the same; for the HPA edit `k8s/30-hpa.yaml` to `maxReplicas: 20` and apply it, because JSON quoting differs in PowerShell. Revert after |
| Clean up | `terraform destroy`, then the empty-list checks of chapter 17.3 | same |

If the `aws login` method was used, Terraform may need exported credentials: Linux or macOS `eval "$(aws configure export-credentials --format env)"`; PowerShell `aws configure export-credentials --format powershell | Invoke-Expression`.

## H.4 Evidence checklist

Collect each item when it is produced and name the file with the id.

| ID | Evidence | How to produce it | Milestone | Used for |
|---|---|---|---|---|
| E-01 | Terraform plan summary (27 to add) | `terraform plan` screenshot | M2 | Report 5 |
| E-02 | Terraform outputs | `terraform output` | M2 | Report 5 |
| E-03 | Nodes ready | `kubectl get nodes -o wide` | M4 | Report 5 |
| E-04 | Pods spread over nodes | `kubectl -n storm get pods -o wide` | M4 | Report 5 |
| E-05 | Budget alarm | Console screenshot | M0 | Report 9 |
| E-06 | ALB target health | `aws elbv2 describe-target-health ...` | M4 | Report 5 |
| E-07 | Board screenshots: lobby, battle, Pending pods, over | Browser screenshots | M5 to M6 | Report 6, video |
| E-08 | HPA decisions | `kubectl -n storm describe hpa storm-api` | M6 | Report 6 |
| E-09 | ASG activity: new machine | `aws autoscaling describe-scaling-activities ...` | M6 | Report 6 |
| E-10 | CloudWatch alarm for the target tracking policy | Console screenshot | M6 | Report 6 |
| E-11 | Saved round JSON and graph | S3 download, `results_graph.py` | M6 | Report 6, 8 |
| E-12 | Security proof 1: S3 least privilege | Section 16.4 | M7 | Report 7 |
| E-13 | Security proof 2: NetworkPolicy | Section 16.4 | M7 | Report 7 |
| E-14 | Security proof 3: host key 403 | Section 16.4 | M7 | Report 7 |
| E-15 | Security group rules | `aws ec2 describe-security-groups ...` | M7 | Report 7 |
| E-16 | IAM policy as code | Terraform file screenshot | M7 | Report 7 |
| E-17 | Test run | `pytest -q` output and `verify.sh` | M3 to M9 | Report 8 |
| E-18 | Rehearsal table: winner per round | `plan.md` measurements | M8 | Report 8 |
| E-19 | Destroy output and empty lists | Section 17.3 | M9 | Report 9 |
| E-20 | Demo video file | OBS export | M8 | Hand-in |
| E-21 | Cost evidence | AWS Billing page after a day | M9 | Report 9 |

## H.5 Video plan (about 7 minutes)

| Time | Scene | What is shown | Say |
|---|---|---|---|
| 0:00 to 0:30 | Hook | Board in lobby, QR code | The question: can five people overload a cloud? |
| 0:30 to 1:15 | The picture | Figure 7.2 | k3s, ALB, two scaling loops, no keys on servers |
| 1:15 to 1:45 | Join | Phones scan, names appear (including labeled bots) | Taps are real HTTP requests |
| 1:45 to 4:15 | Battle | Board, p95 curve, pods Pending, HPA adds pods | Why latency rises before pods arrive; Pending means node full |
| 4:15 to 5:15 | Finale | Time-lapse of ten minutes with captions, new worker joins | The second loop, minutes not seconds |
| 5:15 to 6:15 | Proofs | The three commands of 16.4 | Least privilege, isolation, host key |
| 6:15 to 6:45 | Cleanup | `terraform destroy`, empty lists, cost | Everything removed |
| 6:45 to 7:00 | Close | Title | One sentence of limits: single control plane, HTTP only |

Rules: show a caption "BOT" whenever bots run; record several takes; keep a complete fallback take before the live demo; never show keys, the host key or the `.pem` file on screen.

## H.6 Report outline

| Section | Content | Source in this PRD |
|---|---|---|
| 1. Abstract | Problem, solution, result in 150 words | Chapter 1 |
| 2. Objectives | Goals G1 to G6 and success measures | 1.4, 3 |
| 3. Course mapping | Each unit and where it is used | Appendix F |
| 4. Architecture | Context, deployment, sequence, loops | Chapter 7, Figures 7.1 to 7.4 |
| 5. Implementation | Terraform, Kubernetes, application, bots | Chapters 9 to 14 |
| 6. Scaling behaviour | Measured p95, pods, machines, timings | Chapter 15 and `plan.md` measurements |
| 7. Security | Controls, threat table, three proofs | Chapter 16 |
| 8. Testing | Test strategy, results, rehearsal | Chapter 18 |
| 9. Cost and cleanup | Cost table, budget, destroy evidence | 17.5, 17.6 |
| 10. Limitations and future work | Honest list | 3.4, 20.3 |
| 11. Team contribution | Who did what | Chapter 19 |
| Appendices | Evidence E-01 to E-21 | H.4 |

Every number in sections 6 to 9 must come from `plan.md` or a saved file. Numbers tagged **[M]** in this PRD must be replaced by measured values or labeled as estimates.

## H.7 Before the demo

- Stack applied the day before; one full rehearsal done on the same network that will be used.
- ASG pinned to 1; finale commands in a text file.
- Three terminals ready: pods, HPA, bots.
- Host key typed into the host laptop only; hotspot ready.
- Fallback video on the laptop; budget alarm checked.
- Phone chargers, a spare browser tab with `/lite`.

## H.8 After the demo

- Download results; save screenshots; stop recording.
- `terraform destroy`; run the empty-list checks; delete `kubeconfig.yaml`.
- Update `plan.md` and the evidence table.
- Rotate or delete any key that was ever shown on screen.
