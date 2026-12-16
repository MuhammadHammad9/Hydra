# k8s/secrets.md: the board Secret and the placeholders

The Secret `storm-secrets` holds two keys (D-028, D-056). Neither is ever written to a
file in the repository or printed. The human runs these commands; Claude does not.

| Key | What it is | Used for |
|---|---|---|
| `host-key` | a random 32-character value | the `X-Host-Key` header for scripts, and the signing key of admin sessions |
| `admin-password-hash` | a PBKDF2-SHA256 hash of the admin password (600,000 rounds, random salt) | the login at `/admin`, which opens the projector and the host controls |

The admin password itself is not stored anywhere: only its hash. Keep the password and
the host key in your password manager. You type the password once on the host laptop.

## Create the Secret (after `kubectl apply -f k8s/00-namespace.yaml`)

The admin password hash is made by a small script that needs only Python (no packages).
It asks for the password twice without showing it (at least 12 characters, 4 random
words are fine) and prints only the hash. The host key is generated and passed straight
to kubectl, so neither value appears on screen. Never copy the hash from
`docker-compose.yml`: its password is published there, and the board refuses it in the
cluster (`K8S_MODE=on`).

Git Bash or Linux:

```
HASH="$(python services/board/admin_auth.py hash)"
kubectl -n storm create secret generic storm-secrets \
  --from-literal=host-key="$(openssl rand -hex 16)" \
  --from-literal=admin-password-hash="$HASH"
unset HASH
```

PowerShell (GUID variant, no openssl needed):

```
$h = python services/board/admin_auth.py hash
$k = [guid]::NewGuid().ToString("N")
kubectl -n storm create secret generic storm-secrets --from-literal=host-key=$k --from-literal=admin-password-hash=$h
Set-Clipboard $k      # paste it into your password manager, then clear the clipboard
Remove-Variable k, h
```

Check that it exists without showing the values:

```
kubectl -n storm get secret storm-secrets
```

Do not run `kubectl get secret -o yaml`, `describe` with decoding, or `echo $k`.
The board refuses to start without `HOST_KEY` or with a missing or malformed
`ADMIN_PASSWORD_HASH`, so a missing key shows up as `CreateContainerConfigError` (or a
crash with a one-line reason in `kubectl logs`) on the board pod.

To change the password or rotate the host key: delete the Secret, create it again, then
`kubectl -n storm rollout restart deployment/storm-board`. Either change logs every
admin out, because sessions are signed with a key made from both.

## Placeholders to fill before deploying (TC-K-01)

`grep -n "YOUR_\|REPLACE_" k8s/*.yaml` must print nothing after you fill these:

| File | Value | Where it comes from |
|---|---|---|
| `20-api.yaml` | `YOUR_DOCKERHUB_USER` in the image | Docker Hub user name (Q-02) |
| `40-board.yaml` | `YOUR_DOCKERHUB_USER` in the image | same |
| `40-board.yaml` | `RESULTS_BUCKET` = `REPLACE_WITH_RESULTS_BUCKET` | `terraform output -raw results_bucket` |
| `40-board.yaml` | `AWS_REGION` (set to `us-east-1`, D-049) | must equal the region in `terraform.tfvars` |
| `40-board.yaml` | `COST_PER_HOUR` (0.10, an estimate for 2 x `t3.small` in `us-east-1`, D-053) | region and instance dependent: replace with the cost rate measured in T-024 |
| `40-board.yaml` | `INSTANCE_TYPE` (`t3.small`, D-050) | must equal `instance_type` in Terraform |
| `40-board.yaml` | `PUBLIC_URL` (empty by default) | optional: `http://<alb_dns_name>/play`; empty makes the QR use the Host header |

Never invent these values. Image tags stay `1.0` until a new build is pushed.
