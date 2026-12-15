#!/bin/bash
# Runs once on first boot of every k3s WORKER (started by the Auto Scaling Group).
# Log: /var/log/tapstorm-bootstrap.log   (never use "set -x": the join token would be logged)
set -euo pipefail
exec > >(tee -a /var/log/tapstorm-bootstrap.log) 2>&1

# The node name comes from the EC2 instance id (IMDSv2), so every worker is unique
# and the name tells you which machine it is.
IMDS_TOKEN=$(curl -s -X PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 300")
INSTANCE_ID=$(curl -s -H "X-aws-ec2-metadata-token: $IMDS_TOKEN" http://169.254.169.254/latest/meta-data/instance-id)

# Wait until the server's Kubernetes API port answers.
until (echo > /dev/tcp/${server_ip}/6443) 2>/dev/null; do
  echo "waiting for the k3s server at ${server_ip}..."
  sleep 5
done

curl -sfL https://get.k3s.io | INSTALL_K3S_CHANNEL=stable \
  K3S_URL="https://${server_ip}:6443" K3S_TOKEN="${k3s_token}" sh -s - agent \
  --node-name "agent-$INSTANCE_ID"

echo "k3s agent $INSTANCE_ID installed at $(date)"
