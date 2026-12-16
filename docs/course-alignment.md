# Course alignment: Tap Storm and CE-408 Cloud & Distributed Computing

Written 2026-12-16 from the semester's lecture slides (weeks 1 to 7, 10 to 12) and lab manuals (labs 3 to 10+11). Lecture PDFs `Maas.pdf`, `docker vs vm.pdf` and `serverless computing.pdf` were not read in full; their topics are covered by the week 6th and 7th slides.

## Verdict

**Tap Storm fits the semester closely.** It uses most of what the labs taught, in one working system: IAM roles, EC2, S3, VPC and security groups, ALB with an Auto Scaling Group, user-data bootstrap with IMDSv2, ALB health checks and failover, and Terraform. It also covers the lecture topics on distributed systems, pub/sub, containers, Kubernetes, auto scaling, fault tolerance and cost. It goes beyond the labs in one way that examiners usually reward: it shows **two scaling loops working together** (pods in seconds, machines in minutes), where the labs showed only one (the ASG, Lab 6).

The main gaps are serverless (week 7th and Lab 7), private subnets with a NAT gateway (Lab 5), and message queues (SQS, week 4). Each can be added cheaply or argued in the viva (see the ideas below).

## Lab by lab

| Lab | What the lab taught | Where Tap Storm uses it | Strength |
|---|---|---|---|
| 3 IAM | Least privilege, groups, roles instead of keys | Node role may only `s3:PutObject` on `results/*` (`infra/main.tf`); IAM user instead of root (D-049); Kubernetes RBAC for the board (`k8s/`); security proof 1 (T-070) | Strong |
| 4 EC2 and S3 | Launch EC2, web server, private S3 bucket, versioning, lifecycle, `icacls` on the `.pem` | k3s nodes on EC2; results bucket with public access blocked; round JSON saved to S3 (D-029) | Strong; versioning and lifecycle not used (idea 3) |
| 5 VPC | Custom VPC, public and private subnets, IGW, NAT, bastion, SG referencing SG | Own VPC, two public subnets in two zones, IGW, route table; node SG takes port 80 only from the ALB SG | Partly: no private subnet or NAT by design (D-015, cost) |
| 6 ALB and ASG | Target tracking at 50% CPU, CloudWatch alarms, stress test, step scaling | Worker ASG with target tracking (60%); HPA at 50% does the same for pods; bots are the stress test | Strong; step scaling not compared (idea 6) |
| 7 GCP serverless | Cloud Functions, Cloud Storage, API Gateway, least-privilege service account | Not used | Gap (ideas 1 and 9) |
| 8 EC2 + Flask + S3 | User data with a service, instance role, IMDSv2, two zones, `/health` | User data installs k3s; IMDSv2 hop limit 2; instance role writes to S3; `/api/health`; nodes in two zones | Strong |
| 9 ALB high availability | Health checks, SG layering, failover and recovery timing | ALB target group on `/api/health`; machine self-healing test (T-062); pod deletion test (T-063) | Strong once T-062 runs |
| 10+11 Terraform | init, plan, apply, destroy, state, drift, empty-list checks | Whole stack in `infra/` (27 resources); destroy and empty-list checks are mandatory (NFR-CO-03, TC-I-09) | Strong; drift not demonstrated (idea 5) |

## Lecture by lecture

| Week | Topic | Where Tap Storm uses it |
|---|---|---|
| 1 | NIST definition, service models, characteristics of distributed systems | IaaS (EC2), self-managed PaaS layer (k3s), on-demand self-service, rapid elasticity and measured service are all visible on the projector |
| 2 | Parallel and distributed computing, IPC, pub/sub, client/server, n-tier, SOA | Many API replicas serve one game; Redis pub/sub channel `storm:events`; phone → ALB → API → Redis is an n-tier path; REST endpoints |
| 3 | Virtualization, hypervisors, OS-level virtualization | EC2 (Nitro hypervisor) runs containers (OS-level virtualization): both layers in one stack |
| 4 | AWS EC2, S3, SQS, Elastic Beanstalk; Azure; GCP | EC2 and S3 used; SQS not used (idea 7) |
| 5 | Deployment models; challenges: security, fault tolerance, auto scaling, cost, latency | Public cloud; auto scaling is the game itself; p95 latency is the score; cost per hour shown on the board; fault tolerance tests T-062, T-063 |
| 6th | Containers vs VMs, Docker, orchestration, Kubernetes components | Docker images, k3s (API server, scheduler, etcd/sqlite, controllers), Deployments, HPA, Pending pods visible on screen |
| 7th | Serverless, FaaS, event-driven design, Lambda with S3 trigger | Event-driven inside the app (pub/sub), but no FaaS (idea 1) |
| 10+11 | Open-source IaaS and PaaS, simulators (CloudSim) | k3s is an open-source orchestrator; `tools/capacity_model.py` plays the role of a simulator for capacity |
| 12 | RAID, virtual storage, replication (LRS, ZRS, GRS) | Not used; Redis has no persistence on purpose (D-006). Argue in the viva: S3 stores the results with 11 nines durability across zones |

## Ideas that make it stand out

Ordered by value for marks per hour of work. Cost estimates are [M]. Every idea that changes AWS needs the humans' approval and a decision record before it is built.

1. **Serverless results processor (week 7th, Lab 7).** An S3 `ObjectCreated` event on `results/` triggers a Lambda that reads the round JSON and writes a running season leaderboard (`season/season.json`). Built 2026-12-16 as T-045 (D-060), not yet applied. Shows FaaS, event-driven design and a second least-privilege role (`GetObject` on `results/*`, `PutObject` on `season/*`). In the viva: "pods for steady load, functions for rare events". Terraform: 6 resources. Cost: free tier. Effort: 2 to 3 h.
2. **CloudWatch dashboard and SNS alert (Lab 6, week 5).** A dashboard with ASG CPU, instance count and ALB request count and target response time, shown next to the projector during the finale; an SNS email when the ASG adds a machine. Makes the machine loop visible to the audience. Cost: one dashboard free (3 per account), SNS email free. Effort: 1 to 2 h.
3. **S3 versioning and lifecycle (Lab 4).** Turn on versioning and move `results/` to Infrequent Access after 30 days, delete after 90. Two Terraform blocks; a good viva answer about storage classes and cost. Effort: 30 min.
4. **Failover timer on the projector (Lab 9).** During T-062 the board shows "node lost at 12:03:10, ALB marked it unhealthy after 21 s, replacement Ready after 4 min 40 s". The board already reads nodes; this adds timestamps. Turns a lab exercise into a live demo moment. Effort: 2 h.
5. **Terraform drift demo (Lab 10+11).** Change the ASG max in the console, run `terraform plan`, show the drift, apply to repair it. No code; 5 minutes of the video. Effort: 30 min.
6. **Target tracking vs step scaling (Lab 6).** Run the same bot load twice, once per policy, and plot time to the second machine. Good report chapter; one Terraform variable. Effort: 2 h plus two AWS runs.
7. **SQS for saved rounds (week 4).** Instead of writing to S3 directly, the board puts the result on a queue and the Lambda of idea 1 consumes it, so a slow S3 call never blocks the game. Shows decoupling. Do it only together with idea 1. Effort: 1 h more.
8. **Live cost meter (week 5, pay-as-you-go).** The board already has `COST_PER_HOUR`; show "this round cost $0.004" from node count times rate times seconds. Fix the $0.00 tile found in the review first. Effort: 1 h.
9. **Multicloud webhook (Lab 7, week 5).** The Lambda of idea 1 also posts the winner to a GCP Cloud Run function that keeps a public hall of fame. Shows multicloud, but adds a second account and secret; lowest priority. Effort: 3 h.
10. **Production variant on paper (Lab 5).** A diagram in the report: nodes in private subnets behind a NAT gateway, a bastion or SSM instead of SSH, HTTPS on the ALB. Explains why the demo uses public subnets (D-015: NAT costs about $1 per day) and what changes in production. Effort: 1 h, no AWS.

## Real-world framing for the report and viva

The game is a model of a **sudden traffic spike**, which is the case auto scaling exists for:

- **Ticket and flash sales**: concert tickets or a limited product drop open at a fixed time; thousands of users press the same button at once. Tap Storm's "players win if p95 stays above 500 ms" is the sale page timing out.
- **University portals**: result announcements and course registration open at 9:00 and every student refreshes at once.
- **Live voting and second-screen apps**: TV shows ask the audience to vote within 60 seconds.
- **Black Friday and Eid sales** for online shops in Pakistan.

What the demo shows about these cases, with numbers from the measurements: pods react in seconds but are limited by the machines; new machines take minutes, so a spike shorter than the machine start-up time must be absorbed by spare pods (over-provisioning or a scheduled scale-up before the sale opens); and cost follows load, because the stack shrinks after the spike.

## Suggested order

Ideas 3, 5 and 8 are cheap and can be done with the current stack. Ideas 1 and 2 give the largest gain (they close the serverless gap and make the machine loop visible). Idea 4 fits into T-062. The rest are optional and follow PRD 19.9: tuning (T-060), the finale (T-061) and the security proofs (T-070) come first.
