# 16. Security design and threat model

Tap Storm is a classroom demo that is nevertheless reachable from the public Internet through an ALB. The goals are to show correct least-privilege practice, to avoid the specific errors found in the course manuals, and to avoid accidental leaks of keys. This chapter lists the controls, the threats and the proofs.

## 16.1 Assets and trust boundaries

| Asset | Sensitivity | Where it lives |
|---|---|---|
| AWS credentials of the operator | High | Operator laptop only |
| SSH private key and k3s token | High | Terraform state and `.pem` file (both ignored by Git) |
| Host key | Medium | Kubernetes Secret and the host's browser URL |
| Round results | Low | S3 bucket (private) |
| Player display names | Low | Redis and results JSON |
| The running stack (cost) | Medium | AWS account |

Trust boundaries: Internet to ALB; ALB to nodes; node to AWS APIs (instance role); pod to pod (NetworkPolicy); operator laptop to cluster (kubectl over 6443 from one IP).

## 16.2 Controls by layer

| Layer | Control | Requirement | Proof |
|---|---|---|---|
| AWS IAM | Node role allows only `s3:PutObject` on `results/*` of one bucket; no wildcards | FR-I-09 | TC-S-01 |
| AWS IAM | No access keys on any server; pods use the instance role through IMDSv2 | NFR-SC-01 | TC-I-04 |
| Metadata service | IMDSv2 required (`http_tokens = "required"`), hop limit 2 | FR-I-04 | TC-S-07 |
| Network | Port 80 only from the ALB; 22 and 6443 only from one `/32`; self rule for the cluster | FR-S-05 | TC-S-05 |
| S3 | Public access fully blocked; `force_destroy` only for cleanup | FR-S-06 | TC-S-08 |
| Kubernetes RBAC | Board reads pods, HPAs and nodes; nothing else; API has no token | FR-K-08, FR-K-13 | TC-K-08 |
| NetworkPolicy | Only API and board pods reach Redis | FR-K-10 | TC-S-02 |
| Containers | Non-root uid 10001, read-only root filesystem, no capabilities, no privilege escalation | FR-K-12 | TC-S-06 |
| Application | Rate limit 12 per second per player; body limit 1 KB; name sanitising; names never inserted with `innerHTML` | FR-A-06, FR-S-07, FR-S-08 | TC-A-08, TC-U-20 |
| Host controls | Key compared in constant time; key from a Secret; 403 otherwise | FR-H-06, FR-H-07 | TC-S-03 |
| Supply chain | Pinned dependency versions; `pip-audit`; base image `python:3.12-slim`; build on a trusted laptop | FR-S-10 | TC-S-10 |
| Repository | `.gitignore` for `.pem`, state, tfvars, kubeconfig, `.env`; pre-commit secret scan | FR-S-04 | TC-S-04 |

## 16.3 Threat model (STRIDE-style)

| # | Threat | Category | Likelihood | Impact | Mitigation | Residual |
|---|---|---|---|---|---|---|
| T1 | A player calls `/host/start` or `/host/save` | Elevation | Medium (curious classmates) | Medium | Host key, constant-time compare, 403 | Key in URL over HTTP can be sniffed on the same network; acceptable for a demo |
| T2 | A player floods `/api/fire` with a script | DoS | Medium | Medium | 12 per second per player, HPA absorbs, 100-player cap | A script can create many players; `MAX_PLAYERS` caps total at 300 |
| T3 | A player joins as `<script>` | Tampering (XSS) | Medium | Medium | Server strips non-alphanumeric characters; client uses `textContent` | None |
| T4 | A player pretends to be another by guessing an id | Spoofing | Low | Low | 10 hex characters from `uuid4` (40 bits); ids are not displayed | Acceptable |
| T5 | A pod is compromised and reads the S3 bucket | Information disclosure | Low | Low | Role is write-only on one prefix; bucket is private; contents are public-grade | The role is shared by all pods on a node (D-025) |
| T6 | A compromised pod reaches Redis and tampers with scores | Tampering | Low | Low | NetworkPolicy limits Redis ingress to app pods | Compromised API pod still has access (by design) |
| T7 | The Terraform state or `.pem` is pushed to a public repository | Information disclosure | Medium | High | `.gitignore`, pre-commit hook, documented check before every commit | Human error |
| T8 | Forgotten stack drains the budget | Repudiation / cost | Medium | Medium | Budget alarm, destroy checklist | Needs discipline |
| T9 | Port 22 or 6443 exposed to the world by a typo | Elevation | Low | High | `my_ip_cidr` validated as `/32`; test TC-S-05 | Operator can still edit the group by hand |
| T10 | Man in the middle on plain HTTP | Spoofing / disclosure | Medium (public Wi-Fi) | Low | No sensitive data except the host key; HTTPS is out of scope (D-017) | Host key exposed on hostile networks; use a hotspot for the host laptop |
| T11 | Learner Lab `LabInstanceProfile` is broader than the proof expects | Misleading proof | High in Learner Lab | Low | Say so on camera and show the Terraform policy instead | None |
| T12 | The IMDS is reachable by any pod (hop limit 2) | Elevation | Low | Medium | Stretch: an egress NetworkPolicy blocking 169.254.169.254 for the API pods | Documented, not implemented |
| T13 | Dependency vulnerability | Elevation | Low | Low | Pins, `pip-audit`, short life of the stack | Accepted |

## 16.4 The three on-camera security proofs

| # | Claim | Command | Expected |
|---|---|---|---|
| 1 | Least privilege on S3 | `kubectl -n storm exec deploy/storm-board -- python -c "import boto3; boto3.client('s3').list_objects_v2(Bucket='<bucket>')"` | `AccessDenied`; writing through `/host/save` works |
| 2 | NetworkPolicy isolates Redis | `kubectl run probe -n storm --rm -it --image=redis:7-alpine --restart=Never -- sh -c "timeout 5 redis-cli -h redis ping \|\| echo BLOCKED"` then the same from an API pod | `BLOCKED`, then `True`; delete the policy, probe again `PONG`, re-apply |
| 3 | Host buttons protected | `curl -X POST "$ALB/host/start?key=wrong"` | `403` |

Learner Lab: proof 1 fails to deny because the lab profile is broad; say so and show the Terraform policy.

## 16.5 Secrets handling rules for humans and Claude Code

1. Never print, echo, commit or paste: AWS keys, session tokens, `.pem` contents, `terraform.tfstate`, `terraform.tfvars`, `kubeconfig.yaml`, the host key.
2. Claude Code must not run `terraform apply`, `terraform destroy`, `aws` write commands or `kubectl` against the cluster unless the operator explicitly approves that command in chat. The project settings make Claude Code ask before each of them (Appendix G.11); the operator reads the exact command before approving.
3. The host key is created by a command and typed into the host's URL; it is never stored in a manifest or a note.
4. Before every commit run `git status` and `git diff --cached --stat`; no ignored files may appear.
5. The repository stays private until grading is done.

## 16.6 Compliance notes

No personal data beyond a display name is processed, so no formal privacy review is needed. A short on-screen line on P1 states that taps send real requests to AWS. Bots are always labeled (a transparency requirement for the demo and the video).
