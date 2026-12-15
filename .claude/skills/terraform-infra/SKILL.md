---
name: terraform-infra
description: Create, change or review Terraform under infra/ and the node bootstrap scripts. Use for tasks T-020 to T-024. Never applies anything.
---
# Terraform infrastructure

Read first: `docs/prd/13-infrastructure.md`, `16-security.md` (16.2), Appendix B (`docs/prd/B-appendix-terraform.md`) and the reference files already in `infra/`.

The reference files are parsed but were never planned or applied. Treat them as a strong draft: run the checks, fix what the provider reports, and record every fix in `plan.md`.

Steps:

1. `terraform -chdir=infra fmt` then `validate` (after the human has run `init`).
2. Compare resources with the inventory in Appendix B.7. Expected: 27 resources to add (24 with `existing_instance_profile`).
3. Check the security rules in `.claude/rules/terraform.md`.
4. Ask the `infra-checker` subagent to review.
5. Give the human the exact commands for `init`, `plan`, `apply`, in this order, and wait. Never run apply or destroy.

Common failure texts and fixes are in chapter 17.4 (Terraform and AWS table). Do not fix a failure by widening permissions or opening ports.
