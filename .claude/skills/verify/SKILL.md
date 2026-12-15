---
name: verify
description: Run every local check (lint, tests, page JavaScript syntax, Terraform fmt and validate, manifest validation, secret scan) and report a short pass or fail summary. Use before ticking a task or committing.
---
# Verify

1. Run `bash scripts/verify.sh`. Skipped checks are listed; they are not failures but you must say which were skipped and why.
2. If it fails, read the first error, fix the cause, run again. After two failures on the same error stop and report.
3. Run the specific test ids named in the task (for example `pytest -q -k tc_a_05`; tests are named `test_tc_a_05_<slug>`).
4. Report in this shape: `passed: ...; failed: ...; skipped: ...; not yet testable (needs AWS): ...`.

This skill never runs Terraform apply, kubectl against a live cluster, or anything that needs AWS credentials.
