# 13. Infrastructure design (AWS and Terraform)

The complete reference code is the `infra/` folder of the kit, listed in Appendix B. This chapter explains every resource and the reason for each setting. One Terraform folder (`infra/`) with local state builds everything (D-004).

## 13.1 Accounts, regions and credentials

| Topic | Decision | Notes |
|---|---|---|
| Account types | Personal account, instructor-issued IAM keys (Lab 10), or AWS Academy Learner Lab | Learner Lab cannot create IAM roles: set `existing_instance_profile = "LabInstanceProfile"` |
| Region | `ap-south-1` (Mumbai) preferred; `us-east-1` default in `variables.tf`; Learner Lab usually allows only `us-east-1` and `us-west-2` | Latency to Pakistan is lowest in Mumbai; it does not affect the game (server-side latency) |
| Credentials | `aws configure`, or Learner Lab credentials in `~/.aws/credentials` (include `aws_session_token`), or `aws login` plus `aws configure export-credentials` | Verify with `aws sts get-caller-identity` before any apply |
| Shared accounts | Unique `project_name` per student, for example `tapstorm-ali` | Prevents key-pair and security-group name collisions (a Lab 10 problem) |
| Budget alarm | Created in the Billing console before the first apply, $5 monthly with email | NFR-CO-02 |

## 13.2 Terraform variables

| Variable | Type | Default | Validation | Purpose |
|---|---|---|---|---|
| `region` | string | `us-east-1` | none | AWS region |
| `project_name` | string | none | `^[a-z0-9-]{3,20}$` | Prefix for every name; must be unique in the account |
| `my_ip_cidr` | string | none | valid `/32` IPv4 | SSH and Kubernetes API source |
| `instance_type` | string | `t3.medium` | none | Server and workers (2 vCPU, 4 GiB) |
| `existing_instance_profile` | string | empty | none | Skip IAM creation |

Planned additions (COULD): `worker_min`, `worker_max` (default 1 and 3), `asg_target_cpu` (60).

## 13.3 Resources and their purpose

| Group | Resource | Key settings | Course unit |
|---|---|---|---|
| Lookups | `aws_ec2_instance_type_offerings`, `aws_ami` (Ubuntu 24.04, Canonical) | Zones restricted to those offering the type; AMI by name filter | Lab 10 fix |
| Network | VPC `10.20.0.0/16`, internet gateway, two public subnets (`10.20.1.0/24`, `10.20.2.0/24`) in different zones, one route table | `map_public_ip_on_launch = true`; no NAT | Week 5 |
| Security | `sg-alb`, `sg-nodes` | See section 13.4 | Weeks 4 and 9 |
| Keys | `tls_private_key` (ED25519), `aws_key_pair`, `local_sensitive_file` (mode 0400) | The key also lands in state | Lab 10 |
| Storage | `random_id`, `aws_s3_bucket` (`force_destroy`), `aws_s3_bucket_public_access_block` | Name `<project>-results-<hex>` | Week 4 |
| IAM | Role, inline policy `s3:PutObject` on `<bucket>/results/*`, instance profile (all gated by `count`) | Skipped when `existing_instance_profile` is set | Lab 3, Week 8 |
| Compute | `random_password` for the k3s token; `aws_instance.server` | `user_data_replace_on_change = true`; IMDSv2 required, hop limit 2; 20 GB gp3 | Weeks 4, 8 |
| Scaling | `aws_launch_template.agent`, `aws_autoscaling_group.agents`, `aws_autoscaling_policy.agents_cpu` | See section 13.5 | Week 6 |
| Load balancer | `aws_lb`, `aws_lb_target_group`, one attachment for the server, `aws_lb_listener` on 80 | Idle timeout 120 s; deregistration delay 10 s; health check `/api/health`, interval 10, timeout 5, thresholds 2 | Weeks 6 and 9 |

Resource count: 27 (24 when an existing instance profile removes the three IAM resources). `terraform plan` output must be reviewed once before the first apply (TC-I-01).

## 13.4 Network and security groups

![Figure 13.1: Security group layering](img/fig_sg.svg)

| Rule | Source | Port | Why |
|---|---|---|---|
| `sg-alb` ingress | `0.0.0.0/0` | 80 | Public entry |
| `sg-nodes` ingress | `sg-alb` | 80 | Only the load balancer reaches Traefik |
| `sg-nodes` ingress | `my_ip_cidr` | 22 | SSH for the operator |
| `sg-nodes` ingress | `my_ip_cidr` | 6443 | kubectl |
| `sg-nodes` ingress | `sg-nodes` (self) | all | k3s API 6443, kubelet 10250, flannel VXLAN 8472/udp, between nodes |
| both egress | `0.0.0.0/0` | all | Image pulls, k3s installer, package repositories |

Because there is no NAT gateway, nodes have public IPs. This is the largest conscious security weakness (D-015); the groups confine it.

## 13.5 The worker Auto Scaling Group

| Setting | Value | Reason |
|---|---|---|
| Launch template | Ubuntu 24.04, `t3.medium`, key pair, `sg-nodes`, instance profile, IMDSv2 required with hop limit 2, 20 GB gp3, user data = k3s agent script, tags `Name`, `Role=k3s-agent`, `Project` | Week 6 pattern |
| Detailed monitoring | `monitoring { enabled = true }` | 1-minute CPU data; scale-out starts in about 3 minutes instead of 10 to 15 |
| Capacity | min 1, desired 1, max 3 | One worker keeps cost low; three is the finale ceiling |
| Subnets | Both public subnets (`vpc_zone_identifier`) | Spreads workers over two zones |
| Health check | `EC2` | With `ELB` the ASG would terminate every worker while the app is down or not yet deployed (Traefik answers 404 on `/api/health`), looping forever (D-014) |
| Health-check grace | 300 s | Week 6 timer |
| Default instance warm-up | 180 s | Week 6 timer: a booting machine is not counted in the average |
| Target group | `target_group_arns` = the node target group | Workers register in the ALB automatically |
| Policy | Target tracking, `ASGAverageCPUUtilization`, target 60 | Week 6 policy family |
| Launch template version | `latest_version` | A user-data change creates a new version; existing workers are replaced only by an instance refresh |
| Worker names | `agent-<instance-id>` via IMDSv2 in user data | Unique per machine; the board shortens them |

**Operating rules for the ASG during games** (these are requirements for the operator checklist, not for code):

1. Before tuning and before every demo round, pin `max-size` to 1: `aws autoscaling update-auto-scaling-group --auto-scaling-group-name <asg> --max-size 1`. A scaled-out worker stays about 15 minutes and makes the next round easy for the cloud.
2. Delete stale nodes after a scale-in: `kubectl delete node <name>` (Kubernetes keeps `NotReady` entries for removed machines).
3. Raise `max-size` to 3 only for the finale. The next `terraform apply` restores 3, which is Week 6's manual-versus-policy lesson.
4. Never terminate a worker by hand to save money: the group replaces it. `terraform destroy` removes group and workers.

## 13.6 Bootstrap scripts

| Script | Runs on | What it does | Safety |
|---|---|---|---|
| `userdata-server.sh.tpl` | server | Reads the public IP from IMDSv2, installs k3s server (`--node-name storm-server`, `--write-kubeconfig-mode 644`, `--tls-san <public ip>`) with the shared token | `set -euo pipefail`; log to `/var/log/tapstorm-bootstrap.log`; never `set -x` (would print the token) |
| `userdata-agent.sh.tpl` | each worker | Reads the instance id, waits until the server answers on 6443, installs the k3s agent with `--node-name agent-<instance-id>` | Same |

`INSTALL_K3S_CHANNEL=stable` pins to the stable channel; the exact k3s version is recorded after the first successful deploy in `decision.md`.

## 13.7 State and secrets

| Item | Rule |
|---|---|
| State | Local `terraform.tfstate`; never committed; contains the SSH private key and the k3s token in plain text |
| `terraform.tfvars` | Ignored by Git; `terraform.tfvars.example` is committed |
| Key file | `<project>-key.pem`, mode 0400; on Windows run `icacls` to remove other users |
| kubeconfig | `kubeconfig.yaml` in `infra/` or repo root; ignored; deleted after destroy |
| Remote state | Not used (one operator at a time); a stretch item |

## 13.8 Outputs

| Output | Content |
|---|---|
| `play_url`, `board_url`, `alb_url` | URLs through the ALB DNS name |
| `server_public_ip` | For SSH and kubeconfig |
| `ssh_server` | Ready-made ssh command |
| `results_bucket` | S3 bucket name for the manifests |
| `asg_name` | For the pin and finale commands |
| `kubeconfig_linux_mac`, `kubeconfig_windows` | Ready-made commands that fetch and rewrite `k3s.yaml` with the public IP |

There is intentionally no worker IP output; find workers with `aws ec2 describe-instances --filters "Name=tag:Role,Values=k3s-agent" "Name=instance-state-name,Values=running"`.

## 13.9 Session lifecycle

| Phase | Steps | Time |
|---|---|---|
| Build | `terraform init && terraform fmt && terraform validate && terraform plan -out tfplan && terraform apply tfplan` | 3 to 5 min |
| Bootstrap wait | k3s on server and first worker | 2 to 3 min |
| Connect | Run the kubeconfig command, `export KUBECONFIG=...`, `kubectl get nodes` | 1 min |
| Deploy | Secret, `kubectl apply -f k8s/`, wait for pods | 2 to 3 min |
| Verify | `curl` the health, info, events and host-key checks | 2 min |
| Teardown | Download results, `terraform destroy`, list-based empty checks, delete kubeconfig | 3 to 5 min |

A rebuild from scratch (image already on Docker Hub) takes about 15 to 25 minutes (G6).

## 13.10 Instance and IP changes

Do **not** stop and start instances to save money: public IPs change, the kubeconfig certificate no longer matches (`x509` error), and the ALB, public IPs and disks keep costing. To refresh after an IP change: `terraform apply -replace=aws_instance.server`, then `aws autoscaling start-instance-refresh --auto-scaling-group-name <asg>` so workers rejoin the new server, then rebuild the kubeconfig and redeploy.
