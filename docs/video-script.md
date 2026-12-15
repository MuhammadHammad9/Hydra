# Video script: Tap Storm (T-081, T-082)

Status: script only. Nothing is recorded, and the AWS scenes have never been run. Times and scenes follow PRD H.5. Where a line has [brackets], say only what was actually seen or measured in that take. Cut or reword any line the take does not show.

## Rules for every take
- Caption **BOT** on screen for every second that bots run, including the time-lapse (D-023, FR-T-02).
- Never show keys, the host key, a `.pem` file, `terraform.tfvars`, a kubeconfig, the AWS account id or your public IP. The repository is public and so is the video.
- The host URL carries `?key=`. Open it before recording, go full screen so the address bar is hidden, and check the recorded frame. `H` hides the host bar. If full screen does not work, capture a crop without the address bar.
- Record several takes. Keep one complete fallback take before the live demo (TC-E-04).
- Save the round to S3 and download it before `terraform destroy`.

## OBS scenes
| Scene | Sources | Used in |
|---|---|---|
| 1 Board | Browser window capture (cropped, no address bar), microphone | Hook, join, battle |
| 2 Diagram | Image `docs/prd/img/fig_deploy.svg` (export to PNG if OBS cannot load SVG) | The picture |
| 3 Board and phone | Board, phone mirror or camera inset | Join, battle |
| 4 Terminals | Large-font terminals: pods, HPA, bots | Battle, finale |
| 5 Proofs | One clean terminal, cleared between commands | Proofs, cleanup |
| 6 Title | Text card | Close |

Add a text source "BOT: labeled load bots running" to scenes 1, 3 and 4. Toggle it with a hotkey.

## Script
| Time | OBS scene | What is shown | Spoken line | Caption cue |
|---|---|---|---|---|
| 0:00 to 0:30 | 1 Board | Lobby and QR code | "Can five people overload a cloud? Scan this code and hold the button. We are about to find out." | Title: Tap Storm |
| 0:30 to 1:15 | 2 Diagram | Deployment figure | "Phones reach an Application Load Balancer, which forwards to a small Kubernetes cluster, k3s, on EC2. Two things scale: pods in seconds and machines in minutes. The servers hold no access keys; they use an instance role." | |
| 1:15 to 1:45 | 3 Board and phone | Phones scan, names appear | "Every tap is a real HTTP request that burns 50 milliseconds of CPU in a pod. Names starting BOT are our load scripts." | BOT on as soon as a bot joins |
| 1:45 to 4:15 | 1, 3, 4 | Start the round; p95 curve, pods, HPA | "The host starts the round. Latency climbs first, because the autoscaler has to see the CPU load and then start pods. Players win if the slow end of latency, p95, stays at or above 500 milliseconds for 20 seconds. [New pods appear now.] [Pending pods mean the nodes are full.] [The winner is ...]" | BOT on while bots run; label "warmup 45 s" |
| 4:15 to 5:15 | 4, then 1 | Time-lapse of the ten minute finale, new worker joins | "Now one hundred bots. Pods run out of room, so the second loop adds a machine. This takes minutes, not seconds. [It took ... minutes.]" | BOT on throughout; "time-lapse, x[speed]" |
| 5:15 to 6:15 | 5 Proofs | The three commands of PRD 16.4 (runbook section 8) | "One: a pod tries to list the bucket and is denied, yet saving a result works. Two: a stranger pod cannot reach Redis. Three: a host button with the wrong key returns 403." Say each only after its output appears. | "Proof 1, 2, 3" |
| 6:15 to 6:45 | 5 | `terraform destroy`, empty-list checks, Billing page | "One command removes everything. These lists are empty, and the project cost [amount, or: the bill has not updated yet]." | |
| 6:45 to 7:00 | 6 Title | Title card | "This is a course project, not production: one control-plane node, and plain HTTP only." | |

## Before recording
- Stack applied, ASG pinned to 1, then raised for the finale (runbook sections 4 and 6).
- Bots: `python tools/bots.py --url <ALB> --bots 5 --rate 10 --duration 150 --power --tag demo` for the battle; `--bots 100 --rate 2 --duration 600 --power --tag fin` for the finale. Tuned values may differ (T-060).
- Redaction pass on the edit: proof 1 error text contains an ARN with the account id and instance id; blur it. Terraform output contains the bucket name and IP addresses; blur them.
- Watch the export once end to end (E-20). Video files are git-ignored.
