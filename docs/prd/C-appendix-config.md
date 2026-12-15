# Appendix C. Configuration reference

Every tunable value is an environment variable with a safe default. The code reads each variable once at start-up; invalid values stop the process so the error shows in `kubectl logs`.

## C.1 `storm-api` variables

| Variable | Default | Type | Meaning | Change rule |
|---|---|---|---|---|
| `REDIS_URL` | `redis://redis:6379/0` | URL | Redis connection | Must match the Service name |
| `WORK_MS` | `50` | integer ms | CPU burnt per normal tap | Tuning knob (chapter 15) |
| `HEAVY_MULT` | `5` | integer | Multiplier while the power-up is active | Tuning knob |
| `RATE_LIMIT` | `12` | integer per second | Taps allowed per player per second | Keep above the client's 10 per second |
| `POWER_SECONDS` | `10` | integer s | Length of the power-up | Tuning knob |
| `MAX_PLAYERS` | `300` | integer | Join limit | Raise with care; Redis hash grows |
| `POD_NAME` | from the downward API | string | Pod name shown on events | Never set by hand |
| `NODE_NAME` | from the downward API | string | Node name shown on events | Never set by hand |

## C.2 `storm-board` variables

| Variable | Default | Type | Meaning | Change rule |
|---|---|---|---|---|
| `REDIS_URL` | `redis://redis:6379/0` | URL | Redis connection | Same as API |
| `K8S_MODE` | `on` | `on` or `off` | `off` disables Kubernetes reads (local compose) | `off` only locally |
| `NAMESPACE` | `storm` | string | Namespace to read | Match the manifests |
| `ROUND_SECONDS` | `150` | integer s | Round length | Tuning knob |
| `GRACE_SECONDS` | `45` | integer s | Warmup in which breaches do not count | Tuning knob |
| `BREACH_SECONDS` | `20` | integer s | Time p95 must stay high for players to win | Tuning knob |
| `THRESHOLD_MS` | `500` | integer ms | Latency limit | Tuning knob |
| `HOST_KEY` | none (required) | string | Secret for `/host/*` | From the Secret; never in a file |
| `RESULTS_BUCKET` | empty | string | Bucket for saved rounds; empty disables saving | From `terraform output` |
| `AWS_REGION` | `us-east-1` | string | Region for S3 | Match Terraform `region` |
| `COST_PER_HOUR` | `0.14` | decimal | Hourly cost shown on the board (estimate) | Region-dependent (17.5) |
| `PUBLIC_URL` | empty | URL | Overrides the join URL in the QR code | Only when the host header is wrong |
| `GAME_TITLE` | `Tap Storm` | string | Display name (D-001) | Free to change |

Code constants (not variables): p95 window 10 s, minimum 5 samples, banner 8 s, snapshot period 250 ms, cluster poll 2 s, player refresh 1 s, SSE keep-alive 15 s, queue size 4, pending dots 400, dots per snapshot 60.

## C.3 Phone page constants

Fire period 100 ms, at most 3 requests in flight, poll period 1 s, offline banner after 10 s without a response, name length 16, local storage key `tapstorm.player`.

## C.4 `tools/bots.py` options

| Option | Default | Meaning |
|---|---|---|
| `--url` | required | Base URL (ALB or compose address) |
| `--bots` | 5 | Number of bots (above 300 needs `--force`) |
| `--rate` | 8 | Taps per second per bot |
| `--duration` | 60 | Run length in seconds |
| `--max-in-flight` | 3 | Outstanding requests per bot |
| `--power` | off | Each bot uses its power-up once |
| `--tag` | random 3 characters | Name tag; bots are `BOT-<tag>-NN` |
| `--force` | off | Allow more than 300 bots |

Standard runs are in section 12.3.

## C.5 Terraform variables and outputs

| Variable | Default | Meaning |
|---|---|---|
| `region` | `us-east-1` | AWS region (preferred: `ap-south-1`, D-002) |
| `project_name` | required | Prefix for every resource name, 3 to 20 lowercase characters, digits or hyphens |
| `my_ip_cidr` | required | Operator IPv4 with `/32`; only this address may reach ports 22 and 6443 |
| `instance_type` | `t3.medium` | Size of server and workers |
| `existing_instance_profile` | empty | Use an existing profile (Learner Lab) instead of creating a role |

| Output | Use |
|---|---|
| `play_url` | URL players open |
| `board_url` | URL for the projector (add `?key=` for host buttons) |
| `alb_url` | Base URL for curl and bots |
| `server_public_ip` | k3s server address |
| `ssh_server` | Ready-made SSH command |
| `results_bucket` | Bucket name for the board Deployment |
| `kubeconfig_linux_mac`, `kubeconfig_windows` | Commands that create `kubeconfig.yaml` |
| `asg_name` | Name for `aws autoscaling` commands |

## C.6 Ports and paths

| Port | Where | Purpose |
|---|---|---|
| 80 | ALB, node, Traefik | Public HTTP |
| 8000 | API and board containers | Application |
| 6379 | Redis | Data store |
| 6443 | k3s server | Kubernetes API (operator address only) |
| 22 | Nodes | SSH (operator address only) |
| 10250, 8472/udp | Between nodes | Kubelet and flannel (self rule) |

| Path | Service | Section |
|---|---|---|
| `/api/health`, `/api/join`, `/api/fire`, `/api/power` | API | 9 |
| `/play`, `/board`, `/events`, `/lite`, `/info`, `/qr.svg`, `/healthz`, `/host/*` | Board | 9 |
