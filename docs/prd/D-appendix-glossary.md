# Appendix D. Glossary

| Term | Meaning |
|---|---|
| ALB | Application Load Balancer. AWS service that accepts HTTP from the internet and forwards it to healthy targets. |
| ASG | Auto Scaling Group. A set of EC2 machines whose count follows a policy, between a minimum and maximum. |
| ASGI | The Python standard between web servers (uvicorn) and apps (FastAPI). Middleware can run at its entry (D-009). |
| Breach | A second in which the cloud p95 is at or above the threshold during BATTLE. |
| Bot | A script player named `BOT-<tag>-NN` that sends taps to create load (D-023). |
| CIDR | A way to write an IP range, e.g. `10.20.0.0/16`. `/32` is exactly one address. |
| ClusterRole | Kubernetes rights that are not limited to one namespace, e.g. reading nodes. |
| CPU request / limit | A pod's guaranteed share (request, 250 m) and its maximum (limit, 500 m). 1000 m is one vCPU. |
| Deployment | Kubernetes object that keeps a number of identical pods running. |
| Downward API | Way for a pod to read facts about itself (its name and node) as environment variables. |
| EC2 | AWS virtual machines. |
| HPA | HorizontalPodAutoscaler. Adds or removes pod replicas from CPU use. |
| IAM | AWS Identity and Access Management: users, roles, policies. |
| IMDSv2 | Version 2 of the instance metadata service; needs a session token, blocks simple request-forgery attacks. |
| Ingress | Kubernetes rule that sends HTTP paths to services; served by Traefik in k3s. |
| k3s | A lightweight, certified Kubernetes distribution that runs on one small machine. |
| Launch template | Recipe (image, size, scripts) the ASG uses to start machines. |
| Learner Lab | AWS Academy sandbox. It limits regions and cannot create IAM roles. |
| NetworkPolicy | Kubernetes firewall rule between pods. |
| Node | A machine in the Kubernetes cluster. Here: `storm-server` and `agent-<instance-id>` workers. |
| p95 | The latency below which 95 percent of recent requests fall. Computed by nearest rank (D-039). |
| Pending (pod) | A pod accepted by Kubernetes but not yet placed on a node, often because no node has free CPU. |
| Pod | Smallest Kubernetes unit: one or more containers on one node. |
| Power-up | A once-per-round boost that makes a player's taps five times heavier for 10 seconds. |
| RBAC | Role-based access control in Kubernetes. |
| Redis | In-memory data store used for players, scores and the event channel. |
| Round | One game from Start to OVER. |
| SSE | Server-sent events: a one-way stream over HTTP from server to browser. |
| Security group | AWS firewall attached to instances or load balancers. |
| Target tracking | Scaling policy that keeps a metric near a target value. |
| Terraform | Tool that creates cloud resources from text files and removes them again. |
| Traefik | The reverse proxy / ingress controller bundled with k3s. |
| Warm-up (ASG) | Time before a new instance's metrics count toward scaling decisions (180 s). |
| Warmup (game) | The first 45 seconds of a round in which breaches do not count. |
| [P] [D] [M] | Evidence tags: prototype-tested, designed from documentation, modelled estimate. |
| Δ | Marks a deliberate difference between the PRD and the earlier prototype. |
