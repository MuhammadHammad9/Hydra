# 6. Non-functional requirements

Targets marked **[M]** are starting guesses that milestone M5 or M6 must measure and, if needed, revise through `decision.md`.

## 6.1 Performance and capacity

| ID | Requirement | Target | Test |
|---|---|---|---|
| NFR-PF-01 | `/api/health` latency while all worker threads burn CPU | p99 under 50 ms **[M]** | TC-A-01 |
| NFR-PF-02 | A normal tap on an idle pod | ms between 50 and 80 **[M]** | TC-A-04 |
| NFR-PF-03 | Board snapshot interval | 250 ms, jitter under 100 ms | TC-B-08 |
| NFR-PF-04 | End-to-end dot delay (tap on phone to dot on projector) | under 1.5 s typical **[M]** | TC-U-14 |
| NFR-PF-05 | Snapshot size | under 8 KB; at most 60 dots per snapshot | TC-B-14 |
| NFR-PF-06 | Redis operations per tap | at most 2 round trips (one pipeline for rate limit and flag, one for score and publish) | TC-A-11 |
| NFR-PF-07 | Sustained load the stack must survive | 100 bots x 2 req/s for 10 minutes with no 5xx other than during pod churn | TC-L-10 |
| NFR-PF-08 | Pods from Start to a new ready pod | 25 to 60 s **[M]** | TC-L-01 |
| NFR-PF-09 | Worker machine from alarm to node Ready | about 5 to 6 min **[M]** | TC-L-07 |
| NFR-PF-10 | Board CPU under 100 SSE clients | under 300m **[M]** | TC-B-15 |

## 6.2 Availability and resilience

| ID | Requirement | Target | Test |
|---|---|---|---|
| NFR-AV-01 | Loss of one API pod | No failed tap beyond those in flight; Service removes it within 15 s | TC-K-10 |
| NFR-AV-02 | Loss of one worker node | ALB stops routing to it within about 20 s (two failed checks 10 s apart); pods reschedule | TC-K-11 |
| NFR-AV-03 | Redis restart | Board resubscribes within 1 s; phones recover after rejoin | TC-B-12 |
| NFR-AV-04 | Board restart | Pages reconnect within 4 s; round resets (accepted, D-010) | TC-B-12 |
| NFR-AV-05 | Single control-plane node | Accepted single point of failure (D-003) | n/a |
| NFR-AV-06 | Live demo fallback | A recorded video exists before the live demo | TC-E-04 |

## 6.3 Security (summary; chapter 16 has the detail)

| ID | Requirement |
|---|---|
| NFR-SC-01 | No credentials on any server or in any image; AWS access only via the instance role |
| NFR-SC-02 | Least privilege everywhere: IAM, RBAC, security groups, NetworkPolicy |
| NFR-SC-03 | Secrets never in Git; state files treated as secrets |
| NFR-SC-04 | Containers hardened as in FR-K-12 |
| NFR-SC-05 | The public surface is exactly: ALB port 80, and SSH/6443 from one IP |

## 6.4 Usability and accessibility

| ID | Requirement | Target |
|---|---|---|
| NFR-UX-01 | First-time player from scan to first tap | under 30 s |
| NFR-UX-02 | Phone fire button size | diameter at least 40 percent of the viewport width and at least 150 px |
| NFR-UX-03 | Touch targets | at least 44 x 44 CSS px |
| NFR-UX-04 | Text contrast on phone and board | at least 4.5:1 (WCAG AA); body text on dark surface is about 16:1 |
| NFR-UX-05 | Colour is never the only signal | Phase, breach and pod state also carry text labels |
| NFR-UX-06 | Projector legibility | minimum 18 px body, 32 px headline metrics at 1920 wide, scaled with `vw` |
| NFR-UX-07 | Motion | Respect `prefers-reduced-motion` (FR-B-14) |
| NFR-UX-08 | Supported phones | iOS Safari 16+, Android Chrome 110+, one year of releases |
| NFR-UX-09 | Supported projector browsers | Chrome or Edge latest, Firefox latest |
| NFR-UX-10 | Language | English UI; no text embedded in images |

## 6.5 Maintainability and portability

| ID | Requirement |
|---|---|
| NFR-MT-01 | Each service is one Python file under 500 lines plus a settings block; helper modules only when a file passes 500 lines |
| NFR-MT-02 | Every tunable is an environment variable with a documented default (Appendix C) |
| NFR-MT-03 | Dependencies pinned with exact versions (D-032) |
| NFR-MT-04 | Code formatted with `ruff format` and linted with `ruff check`; JavaScript passes `node --check` |
| NFR-MT-05 | The repository builds on Windows (PowerShell), macOS and Linux with the commands in Appendix H |
| NFR-MT-06 | Infrastructure code passes `terraform fmt -check` and `terraform validate`; manifests pass `kubeconform` or `kubernetes-validate` |

## 6.6 Cost

| ID | Requirement | Target |
|---|---|---|
| NFR-CO-01 | Running cost | about $0.14/h with 1 worker, at most $0.24/h at 3 workers |
| NFR-CO-02 | Budget alarm | Created before first `apply` |
| NFR-CO-03 | Cleanup | Every session ends with `terraform destroy` and the empty-list checks in chapter 17 |
| NFR-CO-04 | Idle forgetting | One forgotten week costs about $24; the budget alarm must email at $5 |

## 6.7 Compatibility matrix

| Component | Version | Notes |
|---|---|---|
| Python | 3.12 in images; 3.10+ for the bot tool | Course manuals' pinned numpy/scikit-learn have no wheels for 3.13, so images use 3.12 |
| Kubernetes (k3s stable channel) | 1.30 or newer | Manifests are valid for 1.31 |
| Terraform | 1.5 or newer | `aws ~> 5.0`, `tls ~> 4.0`, `local ~> 2.5`, `random ~> 3.6` |
| kubectl | 1.30 or newer | |
| AWS CLI | v2 | |
| Docker | Engine or Desktop with buildx | `--platform linux/amd64` |
| Redis | 7 (alpine image) | |
| Ubuntu AMI | 24.04 LTS (Canonical, looked up by name) | |
