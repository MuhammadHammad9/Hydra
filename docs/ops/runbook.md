# Operator runbook: Tap Storm (T-042)

Status: every command here is **[D] designed from documentation**. Nothing has been run against the live stack yet (T-024 and later tick that). Fix this file the first time reality disagrees, and note it in `plan.md` Handover.

Sources: PRD 17.3, 13.5, 13.7, 13.9, 13.10, 14.9, 14.10, 15.3, 16.4, Appendix H.3 and H.7.

## 0. Rules for this runbook

| Rule | Detail |
|---|---|
| Who runs what | Commands marked **HUMAN** change AWS or the cluster. The human types them. Claude Code explains, checks and records, and never runs them (AGENTS.md "Ask the human first"). |
| Read-only commands | Marked **read**. Safe to run any time. |
| Placeholders | `<ASG>`, `<BUCKET>`, `<ALB>`, `<USER>`, `<KEY>`, `<SERVER_IP>` come from `terraform output` or your own account. Never invent them and never paste a real key into a note, chat or commit. |
| Secrets | Never print or commit `*.pem`, `terraform.tfstate*`, `terraform.tfvars`, `kubeconfig.yaml`, AWS keys, the host key or the admin password. |
| Shells | Examples are bash (Git Bash) unless marked PowerShell. Folder names contain a space on the Windows laptop: quote paths. |
| One session | The stack exists only while you work. Every session ends with section 9 (destroy and empty lists). |

## 1. Prerequisites (once)

| Need | Check (read) | Source |
|---|---|---|
| Git, Python 3.12 venv, Docker with buildx, Terraform, AWS CLI v2, kubectl, OBS | `terraform version`, `aws --version`, `kubectl version --client`, `docker buildx version` | T-002, PRD H.2 |
| AWS identity is the right account | `aws sts get-caller-identity` | T-002 |
| Budget alarm at $5 with email exists | AWS Console, Billing, Budgets (evidence E-05) | NFR-CO-02 |
| EC2 vCPU quota is enough for the finale (1 server + 3 workers = 8 vCPU; new accounts sometimes allow 5) | `aws service-quotas get-service-quota --service-code ec2 --quota-code L-1216C47A --region <REGION>` | plan.md Handover |
| `infra/terraform.tfvars` exists (copy of `infra/terraform.tfvars.example`) with `project_name`, `my_ip_cidr` (your IPv4 with `/32`), `region` | `curl -4 ifconfig.me` (PowerShell: `curl.exe -4 ifconfig.me`) | PRD 13.2 |
| Provider lock file covers both operating systems | `terraform -chdir=infra providers lock -platform=windows_amd64 -platform=linux_amd64` | plan.md Handover |
| Images built for `linux/amd64` and pushed to Docker Hub as public | see section 3, step 1 | R-07 |

Learner Lab accounts: set `existing_instance_profile = "LabInstanceProfile"` in `terraform.tfvars` (plan then shows 24 resources, no IAM). Security proof 1 will not deny there; say so (section 8).

## 2. Start of session: apply gate and apply

Do these in order. Stop at the first failure.

| # | Step | Who | Command |
|---|---|---|---|
| 1 | Right account | read | `aws sts get-caller-identity` |
| 2 | Budget alarm exists | read | Console, Billing, Budgets |
| 3 | Your IP is current (it changes between networks) | read | `curl -4 ifconfig.me`, compare with `my_ip_cidr` |
| 4 | Format and validate | read | `terraform -chdir=infra init` then `terraform -chdir=infra fmt -check` then `terraform -chdir=infra validate` |
| 5 | Plan, saved | read (no change) | `terraform -chdir=infra plan -out tfplan` |
| 6 | **A human reads the plan.** Expect 41 resources to add (27, plus 6 for the season Lambda of D-060 and 8 for the dashboard and alerts of D-062; 31 with an existing profile); no wildcards in IAM; ports 22 and 6443 only from your `/32`; no NAT gateway | HUMAN | read the output |
| 7 | Apply the saved plan | **HUMAN** | `terraform -chdir=infra apply tfplan` |
| 8 | Wait 2 to 3 minutes for k3s to start on server and first worker | | |
| 9 | Fix key file permissions (Windows; `file_permission = 0400` does nothing on NTFS) | **HUMAN** (local file change) | PowerShell, in `infra`: `icacls .\<KEY>.pem /inheritance:r /grant:r "$($env:USERNAME):(R)"`. Linux or macOS: `chmod 600 <KEY>.pem` |
| 10 | Write down outputs | read | `terraform -chdir=infra output` (outputs: `play_url`, `board_url`, `alb_url`, `server_public_ip`, `ssh_server`, `results_bucket`, `kubeconfig_linux_mac`, `kubeconfig_windows`, `asg_name`) |
| 11 | Pin the worker group to max 1 (every apply restores max 3) | **HUMAN** | bash `aws autoscaling update-auto-scaling-group --auto-scaling-group-name "$(terraform -chdir=infra output -raw asg_name)" --max-size 1`; PowerShell `aws autoscaling update-auto-scaling-group --auto-scaling-group-name (terraform -chdir=infra output -raw asg_name) --max-size 1` |
| 12 | Confirm min 1, desired 1, max 1 | read | section 4, "Check" row |

Do T-024 checks of `max_size = 3` (TC-I-05) before step 11. Raise the max again only for the finale (section 6).

Notes:
- On Windows a locked `.pem` can make a re-apply or destroy fail; delete the file by hand then.
- The ALB returns 503 right after apply until pods are ready. That is expected (R-18).
- Credentials exported for Terraform if you used `aws login`: bash `eval "$(aws configure export-credentials --format env)"`; PowerShell `aws configure export-credentials --format powershell | Invoke-Expression`.

## 3. First deploy

Run from the repository root. `<ALB>` below means `terraform -chdir=infra output -raw alb_url`.

| # | Step | Who | Command |
|---|---|---|---|
| 1 | Build both images (amd64) into the local Docker, without pushing. Replace `<USER>` with your Docker Hub user | **HUMAN** | `docker buildx build --platform linux/amd64 -t <USER>/storm-api:1.0 --load services/api` and the same for `storm-board` with `services/board` |
| 1a | Fill the placeholders of step 5 now, then run the pre-deploy gate below. Stop at the first failure | read | gate table |
| 1b | Push both images; keep repos public | **HUMAN** (`docker push`) | `docker push <USER>/storm-api:1.0` and `docker push <USER>/storm-board:1.0` |
| 2 | Kubeconfig (it embeds the server IP) | **HUMAN** (writes a secret-bearing file) | Linux or macOS: `terraform -chdir=infra output -raw kubeconfig_linux_mac`, then run that line inside `infra`. Windows: use `-raw kubeconfig_windows` (plain `output` escapes the quotes) and run the printed line in PowerShell inside `infra`. Then `cd ..` back to the repository root |
| 3 | Point kubectl at it | **HUMAN** (local env) | bash `export KUBECONFIG="$PWD/infra/kubeconfig.yaml"`; PowerShell `$env:KUBECONFIG = "$PWD\infra\kubeconfig.yaml"` |
| 4 | Both nodes Ready: `storm-server` and one `agent-i-...` | read | `kubectl get nodes -o wide` (evidence E-03) |
| 5 | Fill placeholders: `YOUR_DOCKERHUB_USER` in `k8s/20-api.yaml`, `k8s/40-board.yaml` and `k8s/45-bots.yaml`; `REPLACE_WITH_RESULTS_BUCKET` and the `AWS_REGION` value in `k8s/40-board.yaml` (bucket from `terraform -chdir=infra output -raw results_bucket`, region from `terraform.tfvars`) | **HUMAN** edits | check: `grep -n "YOUR_\|REPLACE_" k8s/*.yaml` must print nothing (TC-K-01). Optional: set `PUBLIC_URL` on the board if the QR shows the wrong address. **Do not commit the filled manifests** (public repository, D-048): after the session put only the image user and bucket placeholders back (`git restore -p k8s/20-api.yaml k8s/40-board.yaml`), keeping tuned values |
| 6 | Namespace | **HUMAN** | `kubectl apply -f k8s/00-namespace.yaml` |
| 7 | Board Secret with the host key and the admin password hash (a command; never in a file). Use the commands in `k8s/secrets.md` (bash and PowerShell variants; the hash script asks for the password twice and prints only the hash) | **HUMAN** | `k8s/secrets.md`. Never print or decode either key from the cluster; to change the password or rotate the key, recreate the Secret and run `kubectl -n storm rollout restart deployment/storm-board` (this logs every admin out) |
| 8 | Apply all manifests | **HUMAN** | `kubectl apply -f k8s/` |
| 8b | Let Traefik pass on the visitor's address, so the login lock counts per visitor (D-073). Traefik restarts for a few seconds | **HUMAN** | `kubectl apply -f k8s/system/traefik-config.yaml` |
| 8a | Know the layout: Redis, the board and `server-reserve` (a pod that only holds room for k3s, D-069) run on `storm-server` (D-071); the bot driver and most API pods run on the worker | read | `kubectl -n storm get pods -o wide` |
| 9 | Watch until every pod is `1/1 Running` (Ctrl+C to stop) | read | `kubectl -n storm get pods -o wide -w` |
| 10 | HPA shows a percentage within 1 to 2 minutes (`<unknown>/50%` first is normal) | read | `kubectl -n storm get hpa` |
| 11 | Ingress exists | read | `kubectl -n storm get ingress` |
| 12 | Pods spread over both nodes (TC-K-03, evidence E-04) | read | `kubectl -n storm get pods -o wide` |

### Pre-deploy gate (read only; before `kubectl apply`; T-043, PRD 19.8)

Run from the repository root with the venv active. Nothing here changes AWS or the cluster.

| Check | Command (bash) | PowerShell, if different | Pass |
|---|---|---|---|
| Manifest schema, one file at a time | `for f in k8s/*.yaml; do kubernetes-validate --strict -k 1.31.0 "$f" \|\| break; done` | `Get-ChildItem k8s\*.yaml \| ForEach-Object { kubernetes-validate --strict -k 1.31.0 $_.FullName }` | every file passes |
| Dependency audit, API (TC-S-10) | `pip-audit -r services/api/requirements.txt` | same | no known vulnerabilities, or a logged exception |
| Dependency audit, board (TC-S-10) | `pip-audit -r services/board/requirements.txt` | same | same |
| Secrets (TC-S-04) | `bash scripts/check_secrets.sh` | same | `check_secrets: OK` |
| Image architecture | `docker image inspect --format '{{.Os}}/{{.Architecture}}' <USER>/storm-api:1.0 <USER>/storm-board:1.0` | same | `linux/amd64` twice |
| Placeholders (TC-K-01) | `grep -n "YOUR_\\|REPLACE_" k8s/*.yaml` | `Select-String -Path k8s\*.yaml -Pattern 'YOUR_','REPLACE_'` | prints nothing |

Also: the budget alarm exists and a human has read the Terraform plan (section 2).

### Record the k3s version (after the nodes are Ready, step 4)

The bootstrap installs the `stable` channel, so the version is only known now. Read it with `kubectl version` (Server Version) and `kubectl get nodes` (VERSION column). Add a record to `decision.md` under the next free id (skill `record-decision`): the server version, the date, T-041. If its minor version is not 1.31, run the manifest check above again with `-k <that version>`.

### Curl sequence through every layer (read)

bash shown; PowerShell users replace `curl` with `curl.exe` and `$ALB` with `$ALB` set by `$ALB = terraform -chdir=infra output -raw alb_url`.

```
ALB=$(terraform -chdir=infra output -raw alb_url)
curl -i "$ALB/api/health"          # 200 JSON; run 5 times, pod name changes (TC-K-04)
curl -i "$ALB/info"                # 200 JSON from the board
curl -i "$ALB/"                    # board page routes correctly
curl -i "$ALB/board"               # 302 to /admin?next=board: the projector needs the admin login (D-056)
curl -i "$ALB/events"              # 403 without a session or the host key
read -rs HK                        # paste the host key from your password manager; nothing is echoed
curl -N -H "X-Host-Key: $HK" "$ALB/events"   # steady chunks, about 4 per second (TC-K-09); Ctrl+C
unset HK
curl -i -X POST -H "X-Host-Key: wrong" "$ALB/host/start"   # 403 (TC-S-03)
```

PowerShell for the `read -rs` line: `$HK = Read-Host "host key" -MaskInput` (PowerShell 7), then `Remove-Variable HK`. Scripts and curl send the host key only in the `X-Host-Key` header; `?key=` in the address is refused (D-056), so the key never lands in a browser history or an access log.

ALB target health (read; evidence E-06):

```
aws elbv2 describe-target-groups --query "TargetGroups[].[TargetGroupName,TargetGroupArn]" --output text
aws elbv2 describe-target-health --target-group-arn <TG_ARN>
```

Expect every target `healthy`. If the board is empty or the cluster layer fails, work outside in using section 10.

### Smoke round

1. Open `terraform -chdir=infra output -raw board_url` on the host laptop only. It shows the admin login; type the admin password and the projector opens. The console at `/admin` has the round buttons, the join lock, announcements, the player list with Remove, and the admin log. A session lasts 8 hours; log in before the audience arrives and keep that tab open: 25 wrong guesses from anywhere lock the login form for 5 minutes, but an open session keeps working.
2. Scan the QR code with one phone and join.
3. `python tools/bots.py --url <ALB> --bots 2 --rate 4 --duration 20 --tag smoke` should end with `err=0`. Bots show as `BOT-smoke-NN` (D-023).

## 3B. Baseline measurements (T-051)

Take these after the first real round, with the ASG pinned. Write each number into the named row of the `plan.md` Measurements table, with "How measured". Leave a row blank if it was not measured. `<API_POD>` comes from `kubectl -n storm get pods`.

| Measure | Command | `plan.md` Measurements row |
|---|---|---|
| Health latency under load (HUMAN, `kubectl exec`). Start Run A (section 7) in another terminal first | `kubectl -n storm exec <API_POD> -- python -c "import time,urllib.request as u; a=[]; [a.append((time.perf_counter(), u.urlopen('http://127.0.0.1:8000/api/health').read(), time.perf_counter())) for i in range(200)]; d=sorted((e-s)*1000 for s,_,e in a); print('p99_ms', round(d[197],1))"` | `/api/health` p99 while threads are busy |
| Normal tap on an idle pod. No other load; wait 15 s first | terminal 1: `python tools/bots.py --url <ALB> --bots 1 --rate 2 --duration 60 --tag idle`; terminal 2 after 20 s: `curl <ALB>/lite` and read `p95` (server time at ASGI entry, D-009; a p95, so slightly above the typical tap) | Normal tap on an idle pod |
| Dot delay. Film phone and projector in one shot, tap once, count frames from touch to dot; repeat 5 times, take the median | phone camera in slow motion | End-to-end dot delay |
| Board CPU with 100 SSE clients. Start the load, wait 30 s, read CPU several times, note the highest | terminal 1: `python tools/sse_load.py --url <ALB> --clients 100 --duration 120` (expect `failed=0`, about 4 frames per second); terminal 2: `kubectl -n storm top pods -l app=storm-board` | Board CPU with 100 SSE clients |
| No per-tap log lines (TC-K-12), after a round with taps | `kubectl -n storm logs -l app=storm-api --tail=-1 \| grep -c "api/fire"` (PowerShell: `(kubectl -n storm logs -l app=storm-api --tail=-1 \| Select-String 'api/fire' \| Measure-Object).Count`); also read the log itself: only start-up and error lines | none: expect 0; note it in the T-051 evidence line |
| First scale-up and new ready pod, from Start | `kubectl -n storm get hpa -w` and `kubectl -n storm get pods -w` with a stopwatch | Time from start to first HPA scale-up; to a new ready pod |

## 4. Pin the ASG before every tuning or demo round

A scaled-out worker stays about 15 minutes and makes the next round easy for the cloud (PRD 13.5 rule 1).

| Step | Who | bash | PowerShell |
|---|---|---|---|
| Read the group name | read | `ASG=$(terraform -chdir=infra output -raw asg_name)` | `$ASG = terraform -chdir=infra output -raw asg_name` |
| Pin to 1 (before a round, when desired is already 1) | **HUMAN** | `aws autoscaling update-auto-scaling-group --auto-scaling-group-name "$ASG" --max-size 1` | `aws autoscaling update-auto-scaling-group --auto-scaling-group-name $ASG --max-size 1` |
| Pin to 1 after the finale (desired is above 1: AWS rejects a max below desired; this terminates the extra workers) | **HUMAN** | `aws autoscaling update-auto-scaling-group --auto-scaling-group-name "$ASG" --min-size 1 --max-size 1 --desired-capacity 1` | `aws autoscaling update-auto-scaling-group --auto-scaling-group-name $ASG --min-size 1 --max-size 1 --desired-capacity 1` |
| Check | read | `aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$ASG" --query "AutoScalingGroups[].[MinSize,DesiredCapacity,MaxSize]"` | same with `$ASG` |
| Delete stale nodes after a scale-in (Kubernetes keeps `NotReady` entries) | **HUMAN** | `kubectl get nodes` then `kubectl delete node <NAME>` | same |

Never terminate a worker by hand to save money: the group replaces it. `terraform destroy` removes group and workers. The next `terraform apply` restores max 3.

## 5. Demo checklist (PRD 17.3 and H.7)

Day before:
- [ ] Stack applied; a full rehearsal done on the same network as the demo; `kubectl get nodes` shows server and one worker.
- [ ] ASG pinned to 1 (section 4); finale commands (section 6) saved in a text file.
- [ ] Admin password typed on the host laptop only (the site is plain HTTP, so log in over the hotspot, not the venue Wi-Fi); hotspot ready; fallback video on the laptop; budget alarm checked.
- [ ] Chargers, and a spare browser tab with `<ALB>/lite`.

During the demo, keep three terminals open:

| Terminal | Command |
|---|---|
| Pods | `kubectl -n storm get pods -o wide -w` |
| HPA | `kubectl -n storm get hpa -w` |
| Bots | Admin console, Bots panel: number, speed, power-ups, Set bots (D-065). From a terminal: `python tools/bots.py --url <ALB> ...` (section 7) |

Bots must be on screen as labeled (`BOT-<tag>-NN`) and the video caption must say "BOT" while they run (NFR-AV-06).

If the board shows nothing moving: `curl -N -H "X-Host-Key: $HK" <ALB>/events` (the stream is admin-only, D-056). Bursts instead of steady chunks mean the network buffers the stream: switch to the hotspot. If pods restart: `kubectl -n storm describe pod <NAME>` shows "Liveness probe failed"; lower `WORK_MS` or raise `timeoutSeconds`.

The one-page sheet to print or keep open is `docs/ops/demo-day.md`.

## 6. Finale: two loops (T-061)

The finale shows Pending pods (pod loop) and a new worker (machine loop).

| Step | Who | bash | PowerShell |
|---|---|---|---|
| Raise ASG max to 3 | **HUMAN** | `aws autoscaling update-auto-scaling-group --auto-scaling-group-name "$ASG" --max-size 3` | `aws autoscaling update-auto-scaling-group --auto-scaling-group-name $ASG --max-size 3` |
| Raise HPA max to 20 | **HUMAN** | `kubectl -n storm patch hpa storm-api --type merge -p '{"spec":{"maxReplicas":20}}'` | Edit `k8s/30-hpa.yaml`: change `maxReplicas: 10` to `maxReplicas: 20`, then `kubectl apply -f k8s/30-hpa.yaml`. JSON quoting differs in PowerShell, so use the file edit |
| Start 100 bots for 10 minutes | read (load only; the human starts it) | `python tools/bots.py --url <ALB> --bots 100 --rate 2 --duration 600 --power --tag fin` | same |
| Watch Pending pods and the new node | read | `kubectl -n storm get pods -o wide -w`, `kubectl get nodes -w` | same |
| ASG evidence (E-09) | read | `aws autoscaling describe-scaling-activities --auto-scaling-group-name "$ASG" --max-items 3` | same with `$ASG` |
| CloudWatch alarm (E-10) | read | Console, CloudWatch, alarms starting `TargetTracking` | same |
| Revert HPA max to 10 | **HUMAN** | `kubectl -n storm patch hpa storm-api --type merge -p '{"spec":{"maxReplicas":10}}'` | Edit the file back to `maxReplicas: 10` and apply it |
| Pin ASG to 1 again, delete stale nodes | **HUMAN** | section 4 | section 4 |

Record in `plan.md` Measurements: Pending pods seen, time until the new worker is Ready (expect 300 to 360 s [M]), time until scale-in, bot errors. The scale-out can take 3 minutes plus boot; if no machine appears, see section 10 (Auto Scaling Group).

## 7. Tuning (M6, PRD 15.3)

Pin machines first (section 4). Open the three watch windows: `kubectl -n storm get hpa -w`, `kubectl -n storm get pods -o wide -w`, and `kubectl -n storm top pods` on demand.

Bot runs (read; the human starts them):

| Run | Command | Expected |
|---|---|---|
| Smoke | `python tools/bots.py --url <ALB> --bots 2 --rate 4 --duration 20` | `err=0` |
| Run A | `--bots 5 --rate 10 --duration 150` | Cloud wins; p95 above 500 ms early |
| Run B | `--bots 5 --rate 10 --duration 150 --power` | Close game |
| Fill seats | `--bots 3 --rate 6 --duration 150 --tag fill` | Labeled on the board |

### Two power-ups at once (stopping rule, TC-L-05)

The host presses Start, then both commands are started at once (read; the human starts them). Together they make 5 players; two of them use the power-up at the same moment, 70 s after launch.

```
python tools/bots.py --url <ALB> --bots 3 --rate 10 --duration 150 --tag three
python tools/double_power.py --url <ALB> --at 70
```

`double_power.py` must print `[200, 200]`, otherwise repeat the run. Expected: the cloud wins. Reset the round before the next run.

### Run record (one line per run, all runs)

Copy the table into the tuning evidence and fill it during each run. Blank means not measured.

| # | Date, time | Run (A, B, double) | `WORK_MS` | `HEAVY_MULT` | `THRESHOLD_MS` | `BREACH_SECONDS` | HPA max | Winner | Peak pods | Highest battle p95 (ms) | Start to first scale-up (s) | p95 at 60 s (ms) | Change made before this run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | | | | | | | | | | | | | |
| 2 | | | | | | | | | | | | | |
| 3 | | | | | | | | | | | | | |
| 4 | | | | | | | | | | | | | |
| 5 | | | | | | | | | | | | | |
| 6 | | | | | | | | | | | | | |
| 7 | | | | | | | | | | | | | |
| 8 | | | | | | | | | | | | | |

**Change one knob at a time**, then re-run:

| Observation | One change | Command (**HUMAN**) |
|---|---|---|
| Players win Run A | `WORK_MS` to 35 (set on BOTH deployments: the board shows and saves it) | `kubectl -n storm set env deployment/storm-api deployment/storm-board WORK_MS=35` |
| Players win Run A (alternative) | `THRESHOLD_MS` to 700 | `kubectl -n storm set env deployment/storm-board THRESHOLD_MS=700` (restarts the board: round resets, players stay) |
| Cloud wins Run B easily | `WORK_MS` to 70 (both deployments) | `kubectl -n storm set env deployment/storm-api deployment/storm-board WORK_MS=70` |
| Cloud wins Run B easily (alternative) | `BREACH_SECONDS` to 15 | `kubectl -n storm set env deployment/storm-board BREACH_SECONDS=15` |
| Pods Pending in a normal round, or HPA hits 10 and nothing changes | `maxReplicas` to 8 | edit `k8s/30-hpa.yaml`, `kubectl apply -f k8s/30-hpa.yaml` |
| API pods restart in battle | raise liveness `timeoutSeconds` to 10, or lower `WORK_MS` | edit `k8s/20-api.yaml`, apply |

After every live `set env`, edit the matching YAML (`k8s/20-api.yaml` and, for `WORK_MS` and the board settings, `k8s/40-board.yaml`) so the next `kubectl apply` does not undo it. Stopping rule: Run A cloud win 3 of 3, Run B players win at least 2 of 4, two power-ups at once is a cloud win. Then write the final constants into `plan.md` Measurements and a decision record superseding D-038. Tuning a constant outside this protocol needs the human first (AGENTS.md).

Note: `t3` instances run in unlimited CPU-credit mode by default, which can add a small charge and hide throttling during tuning; decide before T-060 whether to accept it.

## 8. Resilience, self-healing and security proofs

All **HUMAN** unless marked read.

| Test | Command | Expect |
|---|---|---|
| Delete an API pod mid-round (TC-K-10) | `kubectl -n storm delete pod <API_POD>` | No visible outage; new pod Ready within 30 s |
| Restart Redis (TC-B-12 platform run) | `kubectl -n storm rollout restart deployment/redis` | Board shows `redis_error` banner, resubscribes within 1 s of return; players and scores are lost (no persistence, D-006) |
| Restart board (TC-U-16) | `kubectl -n storm rollout restart deployment/storm-board` | Round resets to LOBBY, players stay; pages reconnect within 4 s |
| Machine self-healing (TC-L-09, TC-K-11) | find a worker: `aws ec2 describe-instances --filters "Name=tag:Role,Values=k3s-agent" "Name=instance-state-name,Values=running" --query "Reservations[].Instances[].InstanceId"`, then `aws ec2 terminate-instances --instance-ids <WORKER_ID>` | ALB target unhealthy in about 20 s; game continues; ASG launches a replacement. Only for this test (PRD 13.5 rule 4) |
| RBAC proofs (TC-K-08) | the four `kubectl auth can-i` lines of PRD 14.5 (`list pods -n storm`: yes; `list nodes`: yes; `get secrets -n storm`: no; `delete pods -n storm`: no), each with `--as=system:serviceaccount:storm:storm-board` | yes, yes, no, no |

Security proofs (PRD 16.4, T-070):

| # | Command | Expected |
|---|---|---|
| 1 | `kubectl -n storm exec deploy/storm-board -- python -c "import boto3; boto3.client('s3').list_objects_v2(Bucket='<BUCKET>')"` | `AccessDenied`; saving through `/host/save` works. Learner Lab: the lab profile is broad, so say so and show the Terraform policy |
| 2 | `kubectl run probe -n storm --rm -it --image=redis:7-alpine --restart=Never -- sh -c "timeout 5 redis-cli -h redis ping \|\| echo BLOCKED"`, then from an API pod (it has no `redis-cli`): `kubectl -n storm exec deploy/storm-api -- python -c "import redis; print(redis.Redis('redis', socket_timeout=5).ping())"` | `BLOCKED`, then `True`. Deleting the policy and re-probing gives `PONG`; re-apply `k8s/60-networkpolicy.yaml` afterwards |
| 3 | `curl -i "<ALB>/board"`, then `curl -i -X POST "<ALB>/host/start"`, then `curl -i -X POST -H "X-Host-Key: wrong" "<ALB>/host/start"`, then six `curl -i -X POST -H "content-type: application/json" -d '{"password":"wrong"}' "<ALB>/admin/login"` | `302` to `/admin`, `403`, `403`, then `401` four times and `429` twice with `Retry-After`: the wrong key counts as the first of five failures (more `429` if another wrong guess came from this address in the last 15 minutes). The address is then locked out for 15 minutes, for the key and the password alike; a logged-in admin keeps working |

Supporting checks (T-071). `<SG_NODES>` is found by the first command; save outputs under the test id.

| Test | Command | Who | Expected | Evidence |
|---|---|---|---|---|
| TC-S-04 secrets in Git | `git ls-files` then `bash scripts/check_secrets.sh` | read | no `.pem`, state, tfvars or kubeconfig listed; `check_secrets: OK` | E-17 (with the test run) |
| TC-S-05 admin ports | `aws ec2 describe-security-groups --filters "Name=group-name,Values=<PROJECT_NAME>-nodes-sg" --query "SecurityGroups[].IpPermissions"` | read | 22 and 6443 only from your `/32`; 80 only from the ALB group; self rule | E-15 (E-16: screenshot of the IAM policy in `infra/main.tf`) |
| TC-S-06 container hardening | `kubectl -n storm get pods -o yaml`, then `kubectl -n storm exec deploy/storm-api -- python -c "import os; print(os.getuid(), os.path.exists('/var/run/secrets/kubernetes.io/serviceaccount/token'))"` | read, then HUMAN | `runAsUser` 10001 (API and board), `readOnlyRootFilesystem: true`, capabilities drop `ALL`; prints `10001 False` | no E id; keep as TC-S-06 |
| TC-S-07 IMDSv2 | on the node (`ssh_server` output): `curl -s -o /dev/null -w "%{http_code}\n" http://169.254.169.254/latest/meta-data/` | HUMAN | `401` | no E id; TC-S-07 |
| TC-S-08 public access block | `aws s3api get-public-access-block --bucket <BUCKET>` | read | all four flags `true` | no E id; TC-S-08 |
| TC-S-09 stored data | `kubectl -n storm exec deploy/redis -- redis-cli --scan --pattern "storm:*"`, then `... redis-cli hvals storm:players` (prints player names) | HUMAN | only the keys and fields of PRD chapter 8; no personal data beyond the display name | no E id; TC-S-09 |
| TC-S-10 dependency audit | the two `pip-audit` lines of the pre-deploy gate (section 3) | read | no known vulnerabilities, or a logged exception | E-17 |

Known risk to say aloud: the k3s join token sits in user data and pods can read it through the instance metadata service (hop limit 2). Recorded as T12 and S-07; not fixed.

## 8B. Season leaderboard Lambda (T-045, D-060)

Adds 6 resources. Apply them on their own with `-target` so the run does not undo the ASG pin (section 4) or drop the second admin /32 (D-059).

| # | Step | Who | Command |
|---|---|---|---|
| 1 | Plan only the season resources; expect `6 to add, 0 to change, 0 to destroy` | read | `terraform -chdir=infra plan -target=aws_s3_bucket_notification.season -out=season.tfplan` |
| 2 | Apply that plan. If it fails once with "role cannot be assumed", IAM has not spread yet: wait 10 s and run steps 1 and 2 again | **HUMAN** | `terraform -chdir=infra apply season.tfplan` |
| 3 | Finish a round, press Save to S3 on the admin console, wait 10 s, read the season file | **HUMAN** (reads S3) | `aws s3 cp s3://<BUCKET>/season/season.json -` |
| 4 | Read the function log (one line per round, no player id) | read | `aws logs tail /aws/lambda/<PROJECT_NAME>-season --since 10m` |
| 5 | Least privilege: the function may not write `results/` (expect `implicitDeny`) | read | `aws iam simulate-principal-policy --policy-source-arn <SEASON_ROLE_ARN> --action-names s3:PutObject --resource-arns arn:aws:s3:::<BUCKET>/results/x.json --query "EvaluationResults[].EvalDecision"` |

`terraform destroy` removes the function, its role and its log group with the rest of the stack; check with `aws logs describe-log-groups --log-group-name-prefix /aws/lambda/<PROJECT_NAME>-season --query "logGroups[].logGroupName"` (expect `[]`). A full `apply` later needs the `-var extra_admin_cidr=...` of D-059 and puts the ASG max back to 3.

## 8C. Live dashboard, alerts and storage lifecycle (T-046, D-062)

> Saved plan files (`*.tfplan`) and the state hold `alert_email` when it is set: they stay on the operator's laptop (`.gitignore` covers `*.tfplan`). The `asg-scaled-out` alarm also fires when a pre-warm runs 2 workers; that is expected.

Adds a CloudWatch dashboard `<PROJECT_NAME>-live`, an SNS topic `<PROJECT_NAME>-alerts` (plus one email subscription if you pass `alert_email`), alarms (`-asg-scaled-out`, `-alb-unhealthy-hosts`, `-target-5xx`, and `-season-errors` when the season Lambda is on), versioning and a lifecycle on the results bucket, and optional pre-warm scheduled actions. Status [D]: planned read-only on 2026-12-20 (`Plan: 8 to add, 0 to change, 0 to destroy` for the targets below without the email), never applied.

Do **not** target `aws_autoscaling_group.agents`: a read-only plan on 2026-12-20 showed it would also put the pinned max back from 1 to 3, roll a newer Ubuntu image into the launch template, and drop the second admin /32 (D-059). Turn on the group metrics with the AWS CLI instead (step 1); the next full apply writes the same setting from Terraform with no change.

Resource addresses: `aws_cloudwatch_dashboard.live`, `aws_sns_topic.alerts`, `aws_sns_topic_subscription.email[0]` (only with `alert_email`), `aws_cloudwatch_metric_alarm.asg_scaled_out`, `aws_cloudwatch_metric_alarm.alb_unhealthy`, `aws_cloudwatch_metric_alarm.target_5xx`, `aws_cloudwatch_metric_alarm.season_errors[0]` (season on), `aws_s3_bucket_versioning.results`, `aws_s3_bucket_lifecycle_configuration.results`, `aws_autoscaling_schedule.prewarm_up[0]` and `aws_autoscaling_schedule.prewarm_down[0]` (only with `prewarm_at`).

| # | Step | Who | Command |
|---|---|---|---|
| 1 | Turn on group metrics (free at 1-minute granularity) without touching the pin | **HUMAN** | `aws autoscaling enable-metrics-collection --auto-scaling-group-name "$ASG" --granularity 1Minute --metrics GroupMinSize GroupMaxSize GroupDesiredCapacity GroupInServiceInstances GroupPendingInstances GroupTerminatingInstances GroupTotalInstances` (PowerShell: same with `$ASG` unquoted) |
| 2 | Plan only the new resources. Without an email expect `8 to add, 0 to change, 0 to destroy` (7 with the season Lambda off); with an email 9. Anything under "change" or "destroy" means stop | read | bash: see the block below |
| 3 | Apply that plan | **HUMAN** | `terraform -chdir=infra apply obs.tfplan` |
| 4 | Confirm the email: AWS sends "AWS Notification - Subscription Confirmation" to the address; click **Confirm subscription**. Check it took (expect a subscription ARN, not `PendingConfirmation`) | **HUMAN** (email), then read | `aws sns list-subscriptions-by-topic --topic-arn "$(terraform -chdir=infra output -raw alerts_topic_arn)" --query "Subscriptions[].SubscriptionArn"` |
| 5 | Open the dashboard on the side screen (console sign-in needed; set the time range to 1 h and auto-refresh to 10 s) | read | `terraform -chdir=infra output -raw dashboard_url` |
| 6 | Test an alarm without load. The state lasts until the next evaluation (about a minute); the email arrives within a minute | **HUMAN** (changes alarm state) | `aws cloudwatch set-alarm-state --alarm-name <PROJECT_NAME>-target-5xx --state-value ALARM --state-reason "runbook test"` |
| 7 | List alarm states (all `OK` or `INSUFFICIENT_DATA` at rest; `-alb-unhealthy-hosts` is `ALARM` for a few minutes after an apply and while a new worker boots, R-18) | read | `aws cloudwatch describe-alarms --alarm-name-prefix <PROJECT_NAME>- --query "MetricAlarms[].[AlarmName,StateValue]"` |
| 8 | Lifecycle and versioning took | read | `aws s3api get-bucket-versioning --bucket <BUCKET>` (expect `Enabled`) and `aws s3api get-bucket-lifecycle-configuration --bucket <BUCKET> --query "Rules[].ID"` |

Step 2 (bash; PowerShell: same lines joined with spaces, backslashes removed). Add `-var "alert_email=<YOUR_EMAIL>"` and `-target=aws_sns_topic_subscription.email` to subscribe an address; type it on the command line, never into a tracked file:

```
terraform -chdir=infra plan -out=obs.tfplan \
  -target=aws_cloudwatch_dashboard.live \
  -target=aws_sns_topic.alerts \
  -target=aws_cloudwatch_metric_alarm.asg_scaled_out \
  -target=aws_cloudwatch_metric_alarm.alb_unhealthy \
  -target=aws_cloudwatch_metric_alarm.target_5xx \
  -target=aws_cloudwatch_metric_alarm.season_errors \
  -target=aws_s3_bucket_versioning.results \
  -target=aws_s3_bucket_lifecycle_configuration.results
```

During the finale (section 6) watch `-asg-scaled-out` go to `ALARM`: that is the second loop firing, timed by CloudWatch for E-09 and E-10. After the finale the OK email arrives once the group is pinned back to 1.

Flash-sale pre-warm (optional). Real shops add servers before a known spike (a ticket drop) instead of waiting for the CPU policy. With `-var "prewarm_at=2026-12-21T09:00:00Z" -var prewarm_workers=2` (a UTC time in the future), add `-target=aws_autoscaling_schedule.prewarm_up -target=aws_autoscaling_schedule.prewarm_down` to a plan: at that time the group runs 2 workers (min = desired = 2, max 3), and 30 minutes later goes back to min 1, desired 1, max 1. These targets reference the group, so this plan **does** show the group's max going back to 3 and the launch template change; use it only on the finale day, when section 6 raises the max anyway, and pass the `-var extra_admin_cidr=...` of D-059. AWS may start a scheduled action up to 2 minutes late. Remove the actions with a later plan without `prewarm_at`, or `aws autoscaling delete-scheduled-action --auto-scaling-group-name "$ASG" --scheduled-action-name <PROJECT_NAME>-prewarm-up` (and `-prewarm-down`) (**HUMAN**).

Storage lifecycle: round files under `results/` move to STANDARD_IA after 30 days and are deleted after 90; S3 does not move objects under 128 KB by default, so typical round files stay in STANDARD until they expire. Old versions are deleted after 30 days, unfinished uploads after 7. `season/season.json` is kept; only its old versions are cleaned. `force_destroy` still lets `terraform destroy` delete every version. Download results you want to keep (section 9 step 1) before they expire.

## 9. End of session: destroy and empty lists

| # | Step | Who | Command |
|---|---|---|---|
| 1 | Download results (needs the bucket still to exist) | **HUMAN** (reads S3, writes local files) | `aws s3 cp --recursive s3://<BUCKET>/results ./results` |
| 2 | Save screenshots and evidence now; stop recording | | |
| 3 | Destroy. Read the plan; type `yes` | **HUMAN** | `terraform -chdir=infra destroy` |
| 4 | If destroy hangs on the internet gateway or subnets, ALB network interfaces are still releasing: wait 2 to 3 minutes and run again | **HUMAN** | same command |
| 5 | Empty-list check, instances (expect `[]`) | read | `aws ec2 describe-instances --filters "Name=tag:Project,Values=<PROJECT_NAME>" "Name=instance-state-name,Values=pending,running,stopping,shutting-down" --query "Reservations[].Instances[].InstanceId"` |
| 5b | Empty-list check, Auto Scaling groups (expect `[]`) | read | `aws autoscaling describe-auto-scaling-groups --query "AutoScalingGroups[].AutoScalingGroupName"` |
| 6 | Empty-list check, load balancers (expect `[]`) | read | `aws elbv2 describe-load-balancers --query "LoadBalancers[].LoadBalancerName"` |
| 6b | Empty-list check, alarms, dashboard and alert topic of D-062 (expect `[]` three times) | read | `aws cloudwatch describe-alarms --alarm-name-prefix <PROJECT_NAME>- --query "MetricAlarms[].AlarmName"`; `aws cloudwatch list-dashboards --dashboard-name-prefix <PROJECT_NAME>- --query "DashboardEntries[].DashboardName"`; `aws sns list-topics --query "Topics[?contains(TopicArn, '<PROJECT_NAME>-alerts')].TopicArn"` |
| 7 | Delete the local kubeconfig (and unset the variable) | **HUMAN** | bash `rm infra/kubeconfig.yaml; unset KUBECONFIG`; PowerShell `Remove-Item infra\kubeconfig.yaml; Remove-Item Env:KUBECONFIG` |
| 8 | Cost check: Billing lags by hours, so look again the next day (E-21). Planning rates [M] for `t3.small` in `us-east-1` (D-050, D-053): about $0.10 per hour with 1 worker, about $0.16 per hour at 3 workers; a forgotten week about $17 | read | Console, Billing and the budget alarm |
| 9 | Rotate or delete any key that was ever shown on screen | **HUMAN** | |
| 10 | Update `plan.md` Measurements and the evidence tracker | | |

`<PROJECT_NAME>` is the `project_name` in `terraform.tfvars`. The load balancer list is account-wide, so an unrelated ALB in a shared account is not yours.

Do not stop and start instances to save money: public IPs change and the kubeconfig certificate no longer matches (PRD 13.10). If the server IP did change: `terraform -chdir=infra apply -replace=aws_instance.server`, then `aws autoscaling start-instance-refresh --auto-scaling-group-name <ASG>`, rebuild the kubeconfig and redeploy (all **HUMAN**).

## 10. Troubleshooting

Work from the outside in: cloud resource, Kubernetes, pod, application.

### Terraform and AWS

| Symptom | Likely cause | Fix |
|---|---|---|
| "No valid credential sources found" | Terraform cannot see your login | `aws sts get-caller-identity`; `aws configure` or export credentials (section 2 notes) |
| `AccessDenied` on `iam:CreateRole` | Learner Lab or limited account | Set `existing_instance_profile` and apply again (24 resources) |
| Unsupported instance type or zone | Region lacks `t3.small` in a zone | `instance_type = "t3a.small"` (same size; set `INSTANCE_TYPE` in `k8s/40-board.yaml` to match, D-050) |
| `BucketAlreadyExists` | Name clash | Apply again (new suffix) |
| Key pair or security group already exists | Same `project_name` in a shared account | More unique `project_name` |
| Destroy hangs on gateway or subnets | ALB interfaces still releasing | Wait 2 to 3 minutes, run again |
| Service-linked role error for Auto Scaling | Account cannot create it | Account owner runs `aws iam create-service-linked-role --aws-service-name autoscaling.amazonaws.com` once |
| Launch fails or instances do not start | vCPU quota (L-1216C47A) | Request a quota increase, or `max_size = 2` |
| Re-apply or destroy fails on the key file (Windows) | Locked or read-only `.pem` | Delete the file by hand, run again |

### SSH and kubectl

| Symptom | Likely cause | Fix |
|---|---|---|
| `UNPROTECTED PRIVATE KEY FILE` (Windows) | Key readable by others | `icacls .\<KEY>.pem /inheritance:r /grant:r "$($env:USERNAME):(R)"` |
| SSH or kubectl times out | Your public IP changed | Update `my_ip_cidr`, `terraform apply` (seconds) |
| `x509: certificate is valid for ..., not ...` | Server IP changed | Section 9 last paragraph |
| Only `storm-server` in `get nodes` after 5 minutes | Worker did not join | SSH to the worker and read `sudo tail -n 50 /var/log/tapstorm-bootstrap.log` (the server has the same log; use the `ssh_server` output for it). Find the worker IP with `aws ec2 describe-instances --filters "Name=tag:Role,Values=k3s-agent" "Name=instance-state-name,Values=running" --query "Reservations[].Instances[].PublicIpAddress"` |
| `kubectl top` says metrics not available | metrics-server starting | Wait 1 to 2 minutes |

### Pods and the app

| Symptom | Likely cause | Fix |
|---|---|---|
| ALB 503 right after apply or deploy | No healthy target yet; `/api/health` must return 200 through Traefik | Wait for pods `1/1`; check `describe-target-health` |
| ALB 502 or 504 | Traefik reached no working pod | `kubectl -n storm get endpoints`; pod logs |
| Plain-text `404 page not found` | Ingress missing | `kubectl -n storm get ingress`; re-apply `k8s/50-ingress.yaml` |
| `ImagePullBackOff` | Wrong name, placeholder left, private repo | Check the `image:` line; make the Docker Hub repo public |
| `CrashLoopBackOff` with "exec format error" | ARM image on x86 nodes | Rebuild with `--platform linux/amd64`, new tag |
| `CreateContainerConfigError` on the board | Secret missing | Create `storm-secrets` (section 3 step 7) |
| Pods Pending | Out of CPU for requests, or waiting for a new worker | `kubectl -n storm describe pod <NAME>` (Events). In the finale this is expected; otherwise `maxReplicas` 8 or request 200m |
| API pods restart in battle | Liveness failing under load | Raise `timeoutSeconds` or lower `WORK_MS` |
| HPA shows `<unknown>/50%` | No metrics yet | Wait 2 minutes; `kubectl -n storm top pods` |
| Board shows no pods | RBAC or ServiceAccount | `kubectl auth can-i list pods -n storm --as=system:serviceaccount:storm:storm-board` |
| Board loads but nothing moves; `curl -N -H "X-Host-Key: $HK" <ALB>/events` arrives in bursts | The venue network buffers the SSE stream | Switch to the hotspot; keep the fallback video |
| QR shows the wrong address | Proxy peculiarity | Set `PUBLIC_URL` on the board |
| Save returns 400 | `RESULTS_BUCKET` empty | Fix env, apply |
| Save returns `AccessDenied` | Wrong bucket or region, or hop limit 1 | Compare with `terraform -chdir=infra output -raw results_bucket`; check IMDS settings |
| Many 429 responses | Per-player rate limit working | Normal when hammering |

### Auto Scaling Group

| Symptom | Likely cause | Fix |
|---|---|---|
| Workers keep being terminated | Health check type ELB | Must be `EC2` (D-014) |
| No new machine in the finale | Max still 1, average CPU under 60 percent for under 3 minutes | `aws autoscaling describe-scaling-activities --auto-scaling-group-name "$ASG" --max-items 3`; raise max (section 6); check `TargetTracking` alarms |
| New machine runs but is not in `get nodes` | User data failed | Read its bootstrap log |
| `agent-i-...` stuck `NotReady` | Removed by the ASG | `kubectl delete node <NAME>` |
| Next round too easy | Extra worker still running | Pin `--max-size 1` and wait or delete stale nodes |

## 11. Command index by owner

| Who runs it | Commands |
|---|---|
| **HUMAN** (changes AWS, the cluster or secret files) | `terraform apply`, `terraform destroy`, `docker push` / `buildx --push`, `kubectl apply/delete/set/patch/create/rollout/exec/run`, `aws autoscaling update-auto-scaling-group`, `aws ec2 terminate-instances`, `aws s3 cp` to local, kubeconfig fetch |
| Claude Code (explains, checks, records) | `terraform fmt -check`, `validate`, offline checks, `grep` for placeholders, editing this file and `plan.md` |
| Either (read-only) | `aws sts get-caller-identity`, `describe-*`, `kubectl get/describe/logs/top`, `curl` to the ALB, `terraform output` |

## 12. Evidence while operating

Capture as you go (names from `plan.md`): E-01 plan summary, E-02 outputs, E-03 nodes, E-04 pod spread, E-06 target health, E-07 board screenshots, E-08 `kubectl -n storm describe hpa storm-api`, E-09 ASG activity, E-10 CloudWatch alarm, E-11 saved round JSON, E-19 destroy output and empty lists, E-21 cost.
