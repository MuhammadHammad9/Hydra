---
name: teardown
description: Guide the end-of-session cleanup (download results, terraform destroy, empty-list checks, delete kubeconfig). Only when the human invokes it.
disable-model-invocation: true
---
# Teardown

Read: `docs/prd/17-observability-ops.md` (17.3 end of session, 17.6).

Give the human these steps one at a time; do not run destructive commands yourself unless the human approves each exact command.

1. Download results: `aws s3 cp --recursive s3://<bucket>/results ./results` (bucket from `terraform output results_bucket`).
2. `terraform -chdir=infra destroy`; read the plan; the human types `yes`. If it hangs on subnets or the internet gateway, wait 2 to 3 minutes and run it again.
3. Verify nothing is left:
   - `aws ec2 describe-instances --filters "Name=tag:Project,Values=<project>" "Name=instance-state-name,Values=running" --query "Reservations[].Instances[].InstanceId"` prints `[]`.
   - `aws elbv2 describe-load-balancers --query "LoadBalancers[].LoadBalancerName"` shows no Tap Storm load balancer.
4. Delete the local `kubeconfig.yaml`. Keep `terraform.tfstate` until the destroy is confirmed, then it may be deleted.
5. Record the date and result in `plan.md` (T-092 and the cost line).
