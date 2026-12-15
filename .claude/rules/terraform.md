---
paths:
  - "infra/**"
---
# Terraform rules

- One folder, local state. Never read or print `terraform.tfstate`, `terraform.tfvars` or the `.pem` file.
- Never run `apply` or `destroy`; propose the command and wait for the human.
- No IAM wildcards. The node role may only `s3:PutObject` on `results/*` of the results bucket.
- `my_ip_cidr` must stay validated as a `/32`; ports 22 and 6443 only from it.
- IMDSv2 required, hop limit 2 on server and launch template.
- ASG health check type stays `EC2` (D-014). Keep min 1, desired 1, max 3.
- After any edit: `terraform fmt`, `terraform validate`, then ask the `infra-checker` subagent to review.
