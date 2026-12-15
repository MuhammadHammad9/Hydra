---
name: security-proofs
description: Prepare and verify the three on-camera security proofs and the supporting checks (TC-S-01 to TC-S-10). Only when the human invokes it; needs the live AWS stack.
disable-model-invocation: true
---
# Security proofs

Read: `docs/prd/16-security.md` (16.2 to 16.4), `18-testing.md` (18.8, TC-S-*).

1. Proof 1, least privilege on S3: from a board pod a `list_objects_v2` must fail with `AccessDenied`, while Save from the host bar works. In Learner Lab the profile is broader; say so and show the Terraform policy instead.
2. Proof 2, NetworkPolicy: a probe pod cannot reach Redis (`BLOCKED`), an API pod can; delete the policy, probe again (`PONG`), re-apply.
3. Proof 3, host key: `curl -X POST "$ALB/host/start?key=wrong"` returns 403.
4. Supporting checks: security group rules, IMDSv2 required, public access block, container security context, no secrets in Git (`bash scripts/check_secrets.sh`), `pip-audit`.

Give the human each command, ask for the output with secrets removed, compare with the expected result in chapter 16.4, and record pass or fail in `plan.md`. A failed proof is a finding to fix, not something to explain away.
