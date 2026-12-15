# 20. Risks, open questions and viva preparation

## 20.1 Risk register

Scores are likelihood (L) and impact (I) from 1 (low) to 3 (high); exposure is L times I. The owner watches the trigger and carries out the response.

| ID | Risk | L | I | Exposure | Early warning | Mitigation or response | Owner |
|---|---|---|---|---|---|---|---|
| R-01 | The AWS account cannot create IAM roles (Learner Lab) | 2 | 2 | 4 | `terraform plan` errors on `iam:CreateRole` | `existing_instance_profile` variable; say on camera that the lab role is broader; show the policy in Terraform instead of the live proof | A |
| R-02 | The game is unbalanced: players always win or always lose | 3 | 3 | 9 | Run A or B results in M5 | M6 tuning with the stopping rule in 15.3; one constant at a time; keep `capacity_model.py` as a guide only | A+B |
| R-03 | The capacity model is wrong about real behaviour | 3 | 2 | 6 | Real p95 and pod counts differ from Figure 15.1 by a large factor | Treat the model as illustrative; trust measurements; record them in `plan.md` | A+B |
| R-04 | The venue network buffers SSE or blocks port 80 | 2 | 3 | 6 | `curl -N $ALB/events` shows bursts | Mobile hotspot for the board laptop; test the venue the day before; pre-recorded fallback video | A |
| R-05 | The ASG does not add a machine in time during the finale | 2 | 3 | 6 | `describe-scaling-activities` empty after 6 minutes | Raise max in advance; run the finale for 10 minutes; if it fails show the recorded run | A |
| R-06 | k3s or Terraform bootstrap fails on a fresh account | 2 | 3 | 6 | `kubectl get nodes` shows only the server after 5 minutes | Read `/var/log/tapstorm-bootstrap.log`; rerun `apply`; reference scripts were syntax-checked but never executed (see 20.3) | A |
| R-07 | Image architecture mismatch (built on Apple Silicon) | 2 | 2 | 4 | `exec format error` in pod logs | Always `docker buildx build --platform linux/amd64`; check with `docker image inspect` | B |
| R-08 | Cost overrun from a forgotten stack | 2 | 2 | 4 | Budget alarm email | Alarm at $5; destroy checklist; empty-list checks; calendar reminder | A |
| R-09 | Credentials or state leaked to Git | 1 | 3 | 3 | Pre-commit scan; `git status` | `.gitignore`; private repository; rotate any key that was committed | A+B |
| R-10 | Pods restart under load (probes too tight) | 2 | 2 | 4 | Restart count above 0 | D-036 values; raise `timeoutSeconds`; lower `WORK_MS` | B |
| R-11 | Players do not understand the game quickly | 2 | 2 | 4 | TC-E-02 fails in rehearsal | Phone copy review; 10-second tutorial line on P1; script the host intro | B |
| R-12 | Bots mistaken for real players by viewers | 1 | 3 | 3 | Video review | Labels `BOT-...`, spoken disclosure, caption in video (D-023) | B |
| R-13 | Scope creep (extra features) | 3 | 2 | 6 | Tasks not in `plan.md` appear | Out-of-scope list in 3.2; every change needs a decision record | A+B |
| R-14 | Claude Code produces code that passes tests but drifts from the PRD | 2 | 2 | 4 | Reviewer subagent finds mismatch; diff touches unrelated files | Tasks small; acceptance checks cite requirement ids; reviewer at each milestone | A+B |
| R-15 | Time estimates are too low | 3 | 2 | 6 | M2 takes more than 2x its estimate | Contingency list 19.9; day 5 buffer | A+B |
| R-16 | One student is unavailable | 1 | 3 | 3 | Absence announced | Both students read all chapters; evidence and scripts are written down | A+B |
| R-17 | A Kubernetes or AWS feature changes between this PRD and the build | 2 | 2 | 4 | `terraform validate` or `kubernetes-validate` errors | Versions pinned in 7.6 and D-032; read provider changelog; ask Claude Code to fix against the error text, not from memory | A |
| R-18 | The ALB health check marks all nodes unhealthy while the app is starting | 2 | 2 | 4 | Targets unhealthy at first apply | Expected until pods are ready; deploy immediately after `apply`; 503 is normal at this stage | A |

Highest exposure: R-02 (9), then R-03, R-04, R-05, R-06, R-13, R-15 (6 each).

## 20.2 Open questions

| ID | Question | Default used until answered | Who answers | Needed by |
|---|---|---|---|---|
| Q-01 | Which AWS account type and region? | Personal account, `ap-south-1` | Student A | M0 |
| Q-02 | Docker Hub or GHCR for images? | Docker Hub, public | Student B | M3 |
| Q-03 | Submission deadline, report format and video length? | 3-day plan, 7-minute video | Both | M0 |
| Q-04 | Did the course container unit use minikube, kind or EKS? | Not required; k3s is justified in D-003 | Both | M4 |
| Q-05 | Final project display name? | `Tap Storm` (D-001) | Both | M8 |
| Q-06 | Is a public GitHub repository required for grading? | Private until grading is done | Both | M9 |

Claude Code must not stop for these. It uses the default and records the assumption in `decision.md`.

## 20.3 What is verified and what is not

An honest status helps the team know where the surprises will be.

| Item | Status | Meaning |
|---|---|---|
| Application logic (API, board, rules, bots) | **[P]** | A prototype of these services was tested earlier; the PRD changes some behaviour (marked **Δ**). The PRD versions are designs, not tested code. |
| Terraform in Appendix B | **[D]** | Parsed with an HCL parser; the plan, apply and destroy were never run (no Terraform binary or AWS account was available while writing). Expect small fixes at M2. |
| Kubernetes manifests in Appendix A | **[D]** | Validated against Kubernetes 1.31 schemas; never applied to a live cluster. |
| Bootstrap scripts | **[D]** | `bash -n` syntax check only. |
| Capacity model and balance numbers | **[M]** | Computed by a simple model. Real numbers come from M5 and M6. |
| Cost figures | **[D]** | From public price lists at the time of writing; re-check before the first apply. |
| k3s, Claude Code and Terraform provider behaviour | **[D]** | From documentation read while writing; versions move. |

Tags: **[P]** prototype-tested, **[D]** designed from documentation, **[M]** modelled estimate.

## 20.4 Viva preparation

Short, truthful answers. Both students should be able to give each in about 30 seconds.

**Q1. What is the project in one sentence?**
A multiplayer game in which phones send real HTTP requests that burn CPU on a Kubernetes cluster on AWS, while two autoscalers (pods and machines) defend the latency target, shown live on a projector.

**Q2. Why did latency rise before the new pods arrived?**
The HPA works from CPU averaged over time and then needs about 15 to 20 seconds to start pods. During that time the existing pods are saturated and requests wait in their queues. The board shows exactly that gap.

**Q3. Why were some pods Pending?**
Pods ask for 250 m CPU each. When the node CPU is fully reserved the scheduler has nowhere to place them. Adding a machine (the ASG) is the only fix; the Pending state is the proof that pod scaling alone has a ceiling.

**Q4. What is the difference between the HPA and the Auto Scaling Group?**
The HPA changes how many pod replicas run (seconds); the ASG changes how many virtual machines exist (minutes). The first uses metrics-server; the second uses CloudWatch CPU.

**Q5. Why not use EKS?**
Cost (control plane fee), creation time and IAM permission limits. k3s runs standard Kubernetes; the manifests would work on EKS (D-003). The trade-off is a single control-plane node.

**Q6. Why not the Cluster Autoscaler or Karpenter?**
They react to Pending pods, which is better. They need more setup than the time available (D-013). We state the limitation and show it on the board.

**Q7. How do pods write to S3 without access keys?**
The EC2 instances have an instance profile. The AWS library asks the instance metadata service (IMDSv2) for temporary credentials. The role may only `PutObject` under `results/` of one bucket.

**Q8. Prove that the role is least privilege.**
Run `list_objects_v2` from a pod: `AccessDenied`. Save a round from the host button: it works (security proof 1).

**Q9. What does the NetworkPolicy do?**
Only pods labeled as the API or the board may connect to Redis. A probe pod gets `BLOCKED`; deleting the policy lets it through (security proof 2).

**Q10. How are host actions protected?**
A secret host key held in a Kubernetes Secret, compared in constant time. A wrong key returns 403 (security proof 3). We accept that the key is visible in the URL over plain HTTP (D-017, D-018).

**Q11. What are the weakest points of the design?**
Single control-plane node, public subnets without NAT, plain HTTP, one Redis without persistence, and the node-wide instance role. Each is a conscious choice with a listed reason (section 3.4).

**Q12. How do you know the game is fair?**
We cannot prove fairness analytically. We tuned with scripted bots and then ran ten rehearsal rounds; each side won at least three (TC-L-04). The capacity model only guided the first guess.

**Q13. Why is the latency measured on the server and not the phone?**
The phone's network, radio and browser add noise unrelated to the cluster. Server latency is measured at the entry of the application (D-009), so it includes queue waiting but excludes the network.

**Q14. How does the board know the pods?**
It reads the Kubernetes API with a read-only service account (pods, HPAs and nodes) and sends a snapshot four times a second.

**Q15. What would you change to run this in production?**
HTTPS with a certificate, private subnets with NAT, EKS or a three-server k3s, a managed Redis with persistence, Karpenter or the Cluster Autoscaler, IRSA, a metrics stack, signed host tokens and real authentication.

**Q16. Were bots used? How do we know?**
Yes, to create load; every bot is named `BOT-...` and the video says when they run. Real people also played in each round (D-023).

## 20.5 Evidence the examiner can ask for

The detailed checklist with commands is in Appendix H. In short: the Terraform plan summary (27 adds), the three security proofs, HPA events, ASG activity history, the board screenshots of each phase, the results JSON and graph, the budget alarm and the empty-list checks after destroy.
