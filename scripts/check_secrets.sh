#!/usr/bin/env bash
# Fails if secrets or state files are tracked or staged. Safe to run any time; it only reads Git metadata and staged text.
set -u
fail=0

bad_names='(\.pem$|\.key$|terraform\.tfstate|\.tfvars$|(^|/)kubeconfig[^/]*\.yaml$|(^|/)\.env($|\.))'
tracked=$( { git ls-files; git diff --cached --name-only; } 2>/dev/null | sort -u | grep -E "$bad_names" | grep -v -E '\.example$|terraform\.tfvars\.example' || true)
if [ -n "$tracked" ]; then
  echo "BLOCKED: these files must never be committed:"
  echo "$tracked" | sed 's/^/  /'
  fail=1
fi

patterns='AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|aws_secret_access_key[[:space:]]*[=:][[:space:]]*[A-Za-z0-9/+]{30,}|aws_session_token[[:space:]]*[=:][[:space:]]*[A-Za-z0-9/+=]{40,}'
hits=$(git diff --cached -U0 2>/dev/null | grep -E '^\+' | grep -E "$patterns" || true)
if [ -n "$hits" ]; then
  echo "BLOCKED: staged changes contain what looks like a key (lines not shown to avoid copying it)."
  fail=1
fi

# A literal host key in the index (staged and tracked content). Variables and placeholders do not
# start with a value character. Allowed: the documented local key, test values, the name itself.
hostkey='(HOST_KEY|host-key)["'\'']?\]?[[:space:]]*[:=][[:space:]]*["'\'']?[A-Za-z0-9+/_][A-Za-z0-9+/_.=-]*'
allowed='[:=][[:space:]]*["'\'']?(devkey|test-host-key|k|HOST_KEY)$'
hits=$(git grep --cached -I -n -o -E "$hostkey" 2>/dev/null | grep -v -E "$allowed" | cut -d: -f1,2 | sort -u || true)
if [ -n "$hits" ]; then
  echo "BLOCKED: a literal host key value (values not shown) at:"
  echo "$hits" | sed 's/^/  /'
  fail=1
fi

# A literal admin password hash (D-056) in the index. Only the documented local-only hash in
# docker-compose.yml is allowed; the cluster's hash lives in the Secret.
hits=$(git grep --cached -I -n -E 'pbkdf2_sha256\$+[0-9]+\$+' 2>/dev/null | grep -v -E '^docker-compose\.yml:' | cut -d: -f1,2 | sort -u || true)
if [ -n "$hits" ]; then
  echo "BLOCKED: a literal admin password hash (values not shown) at:"
  echo "$hits" | sed 's/^/  /'
  fail=1
fi

if [ "$fail" -eq 0 ]; then
  echo "check_secrets: OK"
fi
exit "$fail"
