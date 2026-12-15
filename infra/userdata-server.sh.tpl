#!/bin/bash
# Runs once on first boot of the k3s SERVER node. Log: /var/log/tapstorm-bootstrap.log
set -euo pipefail
exec > >(tee -a /var/log/tapstorm-bootstrap.log) 2>&1

# Ask the instance metadata service (IMDSv2) for this node's public IP,
# so kubectl on your laptop can trust the cluster certificate.
IMDS_TOKEN=$(curl -sf -X PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 300")
PUBLIC_IP=$(curl -sf -H "X-aws-ec2-metadata-token: $IMDS_TOKEN" http://169.254.169.254/latest/meta-data/public-ipv4)
[ -n "$PUBLIC_IP" ] || { echo "no public IP from the metadata service"; exit 1; }

curl -sfL --retry 5 --retry-delay 5 --retry-all-errors -o /tmp/k3s-install.sh https://get.k3s.io
INSTALL_K3S_CHANNEL=stable K3S_TOKEN="${k3s_token}" sh /tmp/k3s-install.sh server \
  --node-name storm-server \
  --write-kubeconfig-mode 644 \
  --tls-san "$PUBLIC_IP"

echo "k3s server installed at $(date)"
