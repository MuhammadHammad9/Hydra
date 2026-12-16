# k8s/secrets.md: the host key Secret and the placeholders

The host key protects the host buttons (start, reset, save). It lives only in the
Kubernetes Secret `storm-secrets`, key `host-key` (D-028). It is never written to a
file in the repository and never printed. The human runs these commands; Claude does not.

## Create the Secret (after `kubectl apply -f k8s/00-namespace.yaml`)

The value is generated and passed straight to kubectl, so it never appears on screen.
Keep a copy of it in your password manager: you type it once on the host laptop.

Git Bash or Linux (no `echo` of the value):

```
kubectl -n storm create secret generic storm-secrets \
  --from-literal=host-key="$(openssl rand -hex 16)"
```

PowerShell (GUID variant, no openssl needed):

```
$k = [guid]::NewGuid().ToString("N")
kubectl -n storm create secret generic storm-secrets --from-literal=host-key=$k
Set-Clipboard $k      # paste it into your password manager, then clear the clipboard
Remove-Variable k
```

Check that it exists without showing the value:

```
kubectl -n storm get secret storm-secrets
```

Do not run `kubectl get secret -o yaml`, `describe` with decoding, or `echo $k`.
The board refuses to start without `HOST_KEY`, so a missing Secret shows up as
`CreateContainerConfigError` on the board pod. To rotate: delete the Secret, create it
again, then `kubectl -n storm rollout restart deployment/storm-board`.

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
