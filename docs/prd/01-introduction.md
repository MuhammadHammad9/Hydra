# 1. Introduction and product vision

## 1.1 Purpose of this document

This Product Requirements Document (PRD) is the single source of truth for building **Tap Storm**, a crowd-powered autoscaling game that runs on AWS. It is written to be handed to Claude Code (an agentic coding tool) and to two students who will review and demo the result. It states what must be built, how it must behave, which technical decisions are already taken, and how each requirement will be verified.

The document is deliberately explicit. Where a choice exists it names the choice, the alternatives that were rejected, and the consequence. Where something is unknown it says so and assigns a measurement. Nothing in it assumes the reader has seen any earlier conversation.

## 1.2 One-paragraph product summary

Players scan a QR code on a projector, open a web page on their phones, and hold a big button. Each press sends a real HTTP request to an application running in Kubernetes on AWS; every request burns a fixed amount of CPU inside a pod. The cloud defends itself with two autoscalers: a Kubernetes HorizontalPodAutoscaler that adds pods within seconds, and an EC2 Auto Scaling Group that adds machines within minutes. A projector page shows every request as a coloured dot flying into the pod that served it, together with live p95 latency, request rate, pod counts and running cost. If the players keep p95 latency at or above 500 ms for 20 seconds in a row, they win; if the cloud stays fast until the 150-second round ends, the cloud wins. The lesson the game teaches is that **autoscaling lags**: the winning strategy is to stagger power-ups so that new capacity is always one step behind.

## 1.3 Background and why this project exists

The product is the semester project for **CE408L Cloud Computing Lab** (Computer Engineering, Pakistan). Two students have at most five days, with one to two days of 7 to 10 hours as the target. The project must stand out in a live class presentation and in a recorded demo video, and it must demonstrate the course topics: EC2, VPC, security groups, IAM roles, S3, load balancers, Auto Scaling Groups, Terraform, containers and Kubernetes.

Three facts shaped every later decision:

1. **Only about five classmates can play at once.** A load test that needs hundreds of users would fail in class. The design therefore makes a small number of people able to create a large load: hold-to-fire, a small pod CPU request so scaling triggers early, one power-up per player, and a labeled bot finale.
2. **The audience must see the cloud work.** Autoscaling is normally invisible. The projector page exists to make every request, pod and machine visible.
3. **The budget is a few dollars.** The stack costs about $0.14 to $0.24 per hour while running and is destroyed after each session.

## 1.4 Product goals and success definition

| ID | Goal | How we will know (measurable) |
|---|---|---|
| G1 | A live round is understandable to a classmate in under 30 seconds | A first-time player joins and fires within 30 s of scanning, without help (rehearsal observation, TC-E-02) |
| G2 | The cloud visibly reacts | Within 90 s of a 5-player round starting, ready pods grow from 2 to at least 6 (TC-L-01) |
| G3 | The game is close | In 10 rehearsal rounds with real players, each side wins at least 3 times (TC-L-04) |
| G4 | Both scaling loops are demonstrable | One recorded run shows pods scaling and one shows a new EC2 worker joining (TC-L-06, TC-L-07) |
| G5 | The security story is provable on camera | Three proofs succeed: S3 least privilege, NetworkPolicy block, protected host buttons (TC-S-01 to TC-S-03) |
| G6 | Everything is reproducible | `terraform apply` plus a documented command sequence rebuilds the stack in under 25 minutes (TC-I-01) |
| G7 | Cost is controlled | A full day of work stays under 15 USD and nothing is left running afterwards (TC-I-09) |

## 1.5 What the product is not

Tap Storm is **not** a production system and not a benchmarking tool. It does not model real application traffic, it has no accounts, no HTTPS and no persistence beyond the results written to S3. Section 3.4 lists every shortcut and the production alternative.

## 1.6 Document conventions

| Convention | Meaning |
|---|---|
| **MUST / SHOULD / COULD** | Priority of a requirement. *Must* blocks a release; *Should* is expected unless time runs out; *Could* is optional polish. |
| IDs | `FR-` functional, `NFR-` non-functional, `TC-` test case, `D-` decision, `R-` risk, `M` milestone, `T-` task |
| Evidence tags | **[P]** proven in an earlier local prototype run; **[D]** design only, never run; **[M]** value must be measured, the number shown is a starting guess |
| Code font | exact names, paths, environment variables, commands and JSON keys |
| "Δ prototype" | A deliberate change from the earlier prototype, with the reason |
| Time | All timestamps are UTC epoch seconds (float); the UI shows local time only for the cost label |

## 1.7 Reading order

Claude Code should read in this order: chapters 1 to 4 for intent and rules, chapter 5 for the requirement list, chapters 7 to 10 for the software design, chapter 11 for screens, chapters 13 to 15 for the platform, chapter 18 for tests and chapter 19 for the build order. Chapter 21 and `decision.md` hold every decision. Appendix G explains how the Claude Code project files map onto this document.

## 1.8 Status of the work

Nothing is implemented in the repository that will receive this PRD. An earlier prototype of the application code was run locally against a fake Redis (Python 3.13); it validated the game logic, the endpoints and both web pages but never ran on AWS, in Docker or in Kubernetes. Evidence tags in this document reflect that history. The Terraform and Kubernetes designs have been checked for syntax and schema validity only (python-hcl2 parse, `kubernetes-validate` against Kubernetes 1.31) and have never been applied.
