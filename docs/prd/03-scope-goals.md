# 3. Scope, constraints and assumptions

## 3.1 In scope

| Area | Included |
|---|---|
| Application | Two services (`storm-api`, `storm-board`), two static pages (phone, projector), one bot tool, local Docker Compose setup |
| Game | Lobby, warmup, battle, over; scoring; one power-up per player per round; leaderboard; results export |
| Platform | VPC, subnets, ALB, security groups, EC2 k3s server, EC2 Auto Scaling Group of workers, S3 bucket, IAM role, CloudWatch via default metrics, all in Terraform |
| Kubernetes | Namespace, Redis, API Deployment with HPA, board Deployment with RBAC, Ingress, NetworkPolicy, Secret |
| Quality | Automated unit and integration tests, load and balance tests with bots, security proofs, manual UI checklists |
| Delivery | PRD, Claude Code kit (`CLAUDE.md`, `AGENTS.md`, `plan.md`, `decision.md`, skills, subagents), demo script, report evidence list |

## 3.2 Out of scope (and why)

| Item | Why excluded | What a production system would do |
|---|---|---|
| User accounts, passwords, OAuth | A 5-person game needs a name, not an identity | OIDC provider, short-lived tokens |
| HTTPS and a domain name | No domain budget or time | ACM certificate on the ALB, HSTS |
| Multi-region or HA control plane | Cost and time | EKS or three k3s servers with an external datastore |
| Persistent leaderboard across sessions | Rounds are 150 s; S3 JSON is enough | Database such as DynamoDB |
| Anti-cheat beyond rate limiting | Players are classmates | Signed requests, proof of work, server-side nonce |
| Cluster Autoscaler or Karpenter | More setup; the course teaches ASGs | Karpenter reacting to Pending pods |
| Metrics stack (Prometheus, Grafana) | Time; the board is the dashboard | kube-prometheus-stack |
| Private subnets and NAT | About $1 per day and setup time | Nodes in private subnets, ALB in public |
| Mobile apps | A browser page covers all phones | Not needed |
| Internationalisation | Single audience | Resource bundles |

## 3.3 Constraints

| ID | Constraint | Source |
|---|---|---|
| C-01 | Total effort at most 5 days for two students; plan for about 34 elapsed hours per student: four working days of 8 to 9 hours, with day 5 as buffer | Course schedule |
| C-02 | Budget of a few dollars; stack must be destroyable in one command | Student budget |
| C-03 | Must use course technologies: EC2, VPC, SG, IAM, S3, ELB, ASG, Terraform, Docker, Kubernetes | Course content |
| C-04 | Players are in Pakistan; closest AWS region is `ap-south-1` (Mumbai) | Geography |
| C-05 | The demo may run in a classroom network that buffers streams; a mobile hotspot must be possible | Venue risk |
| C-06 | AWS account type is unknown (personal, instructor keys, or Learner Lab with no IAM role creation) | Open question Q-01 |
| C-07 | Docker images are built on a laptop that may be Apple Silicon; nodes are x86 | Tooling |
| C-08 | The video is recorded at home, with remote friends and labeled bots | Deliverable |
| C-09 | Public Git repository must never contain keys, state or kubeconfig | Security |

## 3.4 Deliberate shortcuts

Each shortcut is intentional, documented, and must be stated to the examiner before they ask.

| Shortcut | Reason | Cost of the shortcut | Reference |
|---|---|---|---|
| k3s on EC2 instead of EKS | No $0.10/h control-plane fee, fast creation | Single control-plane node is a single point of failure | D-003 |
| Public subnets, no NAT | Saves cost | Nodes have public IPs; security groups restrict them | D-015 |
| Plain HTTP | No certificate | Host key travels in the URL unencrypted | D-017 |
| One Redis pod without persistence | Simplicity | A Redis restart loses scores mid-round | D-006 |
| One board replica with in-memory clock | Simplicity | A board restart resets the round | D-010 |
| CPU is burned on purpose | Makes CPU scaling visible and repeatable | Real apps are often I/O bound | D-011 |
| Node-wide instance role | No keys anywhere | Any pod on a node can use the role (IRSA would fix this on EKS) | D-025 |
| ASG scales on CPU | Week 6 tool, no extra software | CPU is a proxy; Pending pods use no CPU | D-013 |

## 3.5 Assumptions

| ID | Assumption | If false |
|---|---|---|
| A-01 | `t3.medium` instances are available in the chosen region | Use `t3a.medium` or another region (variable `instance_type`) |
| A-02 | The account may create an ALB, ASG, S3 bucket and (unless Learner Lab) IAM roles | Use `existing_instance_profile`; ask the instructor for permissions |
| A-03 | Docker Hub public images can be pulled by the nodes | Switch to GHCR public packages |
| A-04 | The k3s install script (`get.k3s.io`) and GitHub releases are reachable from public subnets | Pre-bake an AMI (stretch) |
| A-05 | Ubuntu 24.04 AMI lookup by name works in the region | Pin an AMI id in a variable |
| A-06 | About 5 phones and a laptop can reach the ALB from the venue | Mobile hotspot for the laptop; players use mobile data |
| A-07 | The CPU burn rate per tap is stable across pods | Measure in M5; tune `WORK_MS` |
| A-08 | `t3` credits are not exhausted during a demo | Unlimited mode is default; extra cost about $0.05 per vCPU-hour |
| A-09 | Windows, macOS and Linux laptops all occur in the team | Provide commands for all three |

## 3.6 Open questions that must be settled before M2

| ID | Question | Default if unanswered | Owner |
|---|---|---|---|
| Q-01 | Which AWS account type and region? | Personal account, `ap-south-1` | Student A |
| Q-02 | Docker Hub or GHCR for images? | Docker Hub, public | Student B |
| Q-03 | Submission deadline, report format and video length? | 3-day plan, 7 min video | Both |
| Q-04 | Did the course container unit use minikube, kind or EKS? | Not required; k3s is justified in D-003 | Both |
| Q-05 | Final project display name (Tap Storm, Hydra, Crowd vs Cloud)? | `GAME_TITLE=Tap Storm`, see D-001 | Both |
| Q-06 | Is a public GitHub repository required for grading? | Private until grading is done | Both |

## 3.7 Release definition

The product is **releasable** when all MUST requirements in chapter 5 pass their tests, the three security proofs are recorded, one round has been played on AWS with at least two real players, the finale run shows a new EC2 worker joining the cluster, and the stack has been destroyed and rebuilt once from scratch following only the written commands.
