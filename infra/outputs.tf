output "play_url" {
  description = "Players open this (the board shows it as a QR code)."
  value       = "http://${aws_lb.main.dns_name}/play"
}

output "board_url" {
  description = "Put this on the projector. It asks for the admin password first (D-056)."
  value       = "http://${aws_lb.main.dns_name}/board"
}

output "alb_url" {
  value = "http://${aws_lb.main.dns_name}"
}

output "server_public_ip" {
  value = aws_instance.server.public_ip
}

output "ssh_server" {
  value = "ssh -i ${local.key_file} ubuntu@${aws_instance.server.public_ip}"
}

output "results_bucket" {
  value = aws_s3_bucket.results.bucket
}

output "kubeconfig_linux_mac" {
  description = "Run in the infra folder to create kubeconfig.yaml"
  value       = "ssh -o StrictHostKeyChecking=accept-new -i ${local.key_file} ubuntu@${aws_instance.server.public_ip} 'cat /etc/rancher/k3s/k3s.yaml' | sed 's/127.0.0.1/${aws_instance.server.public_ip}/' > kubeconfig.yaml"
}

output "kubeconfig_windows" {
  description = "Run in PowerShell in the infra folder to create kubeconfig.yaml"
  value       = "ssh -o StrictHostKeyChecking=accept-new -i ${local.key_file} ubuntu@${aws_instance.server.public_ip} \"cat /etc/rancher/k3s/k3s.yaml\" | ForEach-Object { $_ -replace '127.0.0.1','${aws_instance.server.public_ip}' } | Out-File -Encoding ascii kubeconfig.yaml"
}

output "asg_name" {
  description = "Worker Auto Scaling Group (pin max_size with the AWS CLI during games)."
  value       = aws_autoscaling_group.agents.name
}

output "season_function" {
  description = "Lambda function that updates season/season.json (empty when disabled)"
  value       = local.season == 1 ? aws_lambda_function.season[0].function_name : ""
}

output "dashboard_url" {
  description = "D-062: live CloudWatch dashboard for the projector side-screen (needs a console sign-in)."
  value       = "https://${var.region}.console.aws.amazon.com/cloudwatch/home?region=${var.region}#dashboards/dashboard/${aws_cloudwatch_dashboard.live.dashboard_name}"
}

output "alerts_topic_arn" {
  description = "D-062: SNS topic the alarms notify."
  value       = aws_sns_topic.alerts.arn
}
