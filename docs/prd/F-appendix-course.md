# Appendix F. Course mapping and lessons from the course manuals

This appendix shows where each course unit appears in the project, so that the examiner's questions have a ready answer, and lists the faults found in the course manuals that the design avoids.

## F.1 Where each course unit appears

| Unit | Where it appears in Tap Storm | One line to say in the viva |
|---|---|---|
| Lab 1 (OpenMP, MPI) | CPU-bound work split across many pods | Adding pods is parallelism; 10 pods do not give five times the throughput because Redis, Traefik and the node vCPUs are shared (Amdahl's law). |
| Lab 3 (IAM) | Node role with only `s3:PutObject` on `results/*`; Kubernetes RBAC for the board | RBAC is Kubernetes' version of IAM: the board may read pods, HPAs and nodes, nothing else. |
| Week 4 (EC2, S3, security groups) | EC2 nodes, key pair, layered security groups, private bucket | Nodes accept port 80 only from the ALB's security group. |
| Week 5 (VPC) | Own VPC, two public subnets, internet gateway, route table | No NAT gateway on purpose, to save cost; production would use private subnets (D-015). |
| Week 6 (scaling) | HPA for pods, ASG for machines | Elasticity at two levels: the HPA does target tracking for pods in seconds; the ASG with a launch template does target tracking for machines in minutes. Warm-up and grace period are Week 6's timers. |
| Week 7 (Google Cloud) | Discussed, not built | Cloud Run scales per request with no HPA to tune; Tap Storm shows what that hides. |
| Week 8 (Flask on EC2, IAM role) | Instance role, metadata service, user data bootstrap, non-root service | Pods reach the role through IMDSv2 with hop limit 2; no access keys on any server. |
| Week 9 (ALB) | ALB, target group, health checks, security-group layering | Stop a node and the ALB stops sending to it within about 20 seconds. |
| Lab 10 (Terraform) | All AWS resources as code, outputs, destroy | One `apply` builds everything; one `destroy` removes it. |
| Containers unit | Dockerfiles, registry, Compose, Deployments, Services, Ingress, probes, HPA, RBAC, NetworkPolicy, Secrets, downward API | Docker packages the app, Kubernetes runs and scales it, Terraform builds the machines it runs on. |

## F.2 Faults found in the course manuals and how the design avoids them

| Problem in the manuals | Where | How Tap Storm handles it |
|---|---|---|
| The `lab-admin` policy allows `AttachRolePolicy` plus `PassRole` to EC2, so a student could make themselves admin | Week 4 | Terraform creates one narrow role that can only `s3:PutObject` into `results/` of one bucket |
| Key pair and security group names collide when two Terraform folders share a `project_name` | Lab 10 | One folder; every name comes from a unique `project_name` |
| One us-east-1 zone does not offer t3 instances and subnet order is not guaranteed | Lab 10 | Terraform picks only zones that offer the instance type |
| numpy 1.26.4 and scikit-learn 1.5.1 have no ready packages for Python 3.13 or 3.14 | Week 8 | Services use `python:3.12-slim` images |
| boto3 needs the `botocore[crt]` extra to use `aws login` credentials | Week 8 | The laptop uses the AWS CLI and Terraform only; pods use the instance role |
| Weeks 8 and 9 quote the old "750 free hours" free tier, which changed in July 2025 | Weeks 8, 9 | Budget for t3.medium with credits or a few dollars; destroy after each session |
| Weeks 6 and 9 say ALB cross-zone balancing is always on; it can now be turned off per target group | Weeks 6, 9 | Not relied on |
| Long-lived access keys handed out in a shared account | Lab 10 | Use a unique `project_name`; destroy the same day |
| Learner Lab sandboxes cannot create IAM roles | Lab 3 | Set `existing_instance_profile` |

## F.3 Items the course did not give

The container unit had no manual, so Docker and Kubernetes content in this PRD comes from public documentation and **[D]** evidence. Question Q-04 asks whether the course used minikube, kind or EKS; the answer does not block the project.
