# ---------------------------------------------------------------- observability and storage lifecycle (D-062, T-046)
# A CloudWatch dashboard for the projector side-screen, alarms that email the operators,
# versioning and a lifecycle on the results bucket, and an optional scheduled pre-warm.
# Alarms and the dashboard name the worker group and the season function by plain name
# (locals in main.tf), so `terraform plan -target=...` on them never touches the group.

locals {
  dashboard_name = "${var.project_name}-live"
  alb_dims       = ["LoadBalancer", aws_lb.main.arn_suffix]
  tg_dims        = ["TargetGroup", aws_lb_target_group.nodes.arn_suffix, "LoadBalancer", aws_lb.main.arn_suffix]
  asg_dims       = ["AutoScalingGroupName", local.asg_name]
  fn_dims        = ["FunctionName", local.season_function_name]

  base_widgets = [
    {
      type = "metric", x = 0, y = 0, width = 12, height = 6
      properties = {
        title   = "Cloud reply time p95 (game line at ${var.game_threshold_ms} ms)"
        region  = var.region
        view    = "timeSeries"
        stat    = "p95"
        period  = 60
        metrics = [concat(["AWS/ApplicationELB", "TargetResponseTime"], local.alb_dims, [{ label = "ALB p95 (s)" }])]
        annotations = {
          horizontal = [{ label = "game threshold", value = var.game_threshold_ms / 1000 }]
        }
        yAxis = { left = { min = 0, label = "seconds" } }
      }
    },
    {
      type = "metric", x = 12, y = 0, width = 12, height = 6
      properties = {
        title   = "Taps reaching the cloud (requests per minute)"
        region  = var.region
        view    = "timeSeries"
        stat    = "Sum"
        period  = 60
        metrics = [concat(["AWS/ApplicationELB", "RequestCount"], local.alb_dims, [{ label = "requests" }])]
      }
    },
    {
      type = "metric", x = 0, y = 6, width = 8, height = 6
      properties = {
        title  = "Machines behind the load balancer"
        region = var.region
        view   = "timeSeries"
        stat   = "Maximum"
        period = 60
        metrics = [
          concat(["AWS/ApplicationELB", "HealthyHostCount"], local.tg_dims, [{ label = "healthy", color = "#2ca02c" }]),
          concat(["AWS/ApplicationELB", "UnHealthyHostCount"], local.tg_dims, [{ label = "unhealthy", color = "#d62728" }]),
        ]
      }
    },
    {
      type = "metric", x = 8, y = 6, width = 8, height = 6
      properties = {
        title  = "Second loop: worker machines (Auto Scaling Group)"
        region = var.region
        view   = "timeSeries"
        stat   = "Maximum"
        period = 60
        metrics = [
          concat(["AWS/AutoScaling", "GroupInServiceInstances"], local.asg_dims, [{ label = "in service" }]),
          concat(["AWS/AutoScaling", "GroupDesiredCapacity"], local.asg_dims, [{ label = "desired" }]),
        ]
        yAxis = { left = { min = 0, max = 4 } }
      }
    },
    {
      type = "metric", x = 16, y = 6, width = 8, height = 6
      properties = {
        title   = "Worker CPU (average over the group)"
        region  = var.region
        view    = "timeSeries"
        stat    = "Average"
        period  = 60
        metrics = [concat(["AWS/EC2", "CPUUtilization"], local.asg_dims, [{ label = "CPU %" }])]
        annotations = {
          horizontal = [{ label = "ASG target (D-013)", value = 60 }]
        }
        yAxis = { left = { min = 0, max = 100 } }
      }
    },
    {
      type = "metric", x = 0, y = 12, width = 12, height = 6
      properties = {
        title   = "Pod errors seen by the load balancer (5XX per minute)"
        region  = var.region
        view    = "timeSeries"
        stat    = "Sum"
        period  = 60
        metrics = [concat(["AWS/ApplicationELB", "HTTPCode_Target_5XX_Count"], local.alb_dims, [{ label = "target 5XX" }])]
      }
    },
  ]

  season_widgets = [
    {
      type = "metric", x = 12, y = 12, width = 12, height = 6
      properties = {
        title  = "Season Lambda (D-060)"
        region = var.region
        view   = "timeSeries"
        period = 300
        metrics = [
          concat(["AWS/Lambda", "Invocations"], local.fn_dims, [{ stat = "Sum", label = "invocations" }]),
          concat(["AWS/Lambda", "Errors"], local.fn_dims, [{ stat = "Sum", label = "errors" }]),
          concat(["AWS/Lambda", "Duration"], local.fn_dims, [{ stat = "Maximum", label = "max duration (ms)", yAxis = "right" }]),
        ]
      }
    },
  ]

  alarm_actions = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_dashboard" "live" {
  dashboard_name = local.dashboard_name
  dashboard_body = jsonencode({
    widgets = concat(local.base_widgets, local.season == 1 ? local.season_widgets : [])
  })
}

# ---------------------------------------------------------------- alerts
# Not encrypted with the AWS-managed SNS key: CloudWatch alarms cannot publish to a topic
# that uses it. The topic carries alarm names and states only.
resource "aws_sns_topic" "alerts" {
  name = "${var.project_name}-alerts"
}

resource "aws_sns_topic_subscription" "email" {
  count     = nonsensitive(var.alert_email != "") ? 1 : 0
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# The second scaling loop fired: more than one worker in service. Missing data (group
# metrics not yet flowing) is treated as "not scaled out".
resource "aws_cloudwatch_metric_alarm" "asg_scaled_out" {
  alarm_name          = "${var.project_name}-asg-scaled-out"
  alarm_description   = "Second loop fired: the worker group has more than one machine in service (D-013). Pin it back after the finale (runbook section 4)."
  namespace           = "AWS/AutoScaling"
  metric_name         = "GroupInServiceInstances"
  dimensions          = { AutoScalingGroupName = local.asg_name }
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 1
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
}

# A machine behind the ALB fails its health check for 2 minutes. Expected for a few minutes
# after apply (R-18) and while a new worker boots in the finale; otherwise a real fault.
resource "aws_cloudwatch_metric_alarm" "alb_unhealthy" {
  alarm_name          = "${var.project_name}-alb-unhealthy-hosts"
  alarm_description   = "A node behind the load balancer has failed /api/health for 2 minutes (expected briefly after apply and while a new worker boots)."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "UnHealthyHostCount"
  dimensions          = { TargetGroup = aws_lb_target_group.nodes.arn_suffix, LoadBalancer = aws_lb.main.arn_suffix }
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 2
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
  ok_actions          = local.alarm_actions
}

# Pods answering with errors. The ALB sends no data point in a minute without 5XX, so
# missing data means healthy.
resource "aws_cloudwatch_metric_alarm" "target_5xx" {
  alarm_name          = "${var.project_name}-target-5xx"
  alarm_description   = "More than 10 server errors from the pods in one minute."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HTTPCode_Target_5XX_Count"
  dimensions          = { LoadBalancer = aws_lb.main.arn_suffix }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 10
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
}

resource "aws_cloudwatch_metric_alarm" "season_errors" {
  count               = local.season
  alarm_name          = "${var.project_name}-season-errors"
  alarm_description   = "The season Lambda (D-060) failed on a saved round; read its log (runbook 8B step 4)."
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = { FunctionName = local.season_function_name }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_actions       = local.alarm_actions
}

# ---------------------------------------------------------------- results bucket lifecycle
# Versioning keeps an overwritten or deleted round file for 30 days. force_destroy on the
# bucket still lets `terraform destroy` delete every version and delete marker.
resource "aws_s3_bucket_versioning" "results" {
  bucket = aws_s3_bucket.results.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "results" {
  bucket = aws_s3_bucket.results.id

  # Round files: cheaper storage after 30 days, gone after 90. S3 does not move objects
  # under 128 KB by default, so small round files stay in STANDARD until they expire.
  rule {
    id     = "round-results"
    status = "Enabled"
    filter {
      prefix = "results/"
    }
    transition {
      days          = 30
      storage_class = "STANDARD_IA"
    }
    expiration {
      days = 90
    }
  }

  # Whole bucket, season/ included: only old versions, stale delete markers and unfinished
  # uploads are cleaned. The current season file is kept.
  rule {
    id     = "versions-and-uploads"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration {
      noncurrent_days = 30
    }
    expiration {
      expired_object_delete_marker = true
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }

  depends_on = [aws_s3_bucket_versioning.results]
}

# ---------------------------------------------------------------- flash-sale pre-warm (optional)
# Like adding servers before a ticket drop: at prewarm_at the group runs prewarm_workers
# machines (min = desired, so the CPU policy cannot scale them in), and 30 minutes later it
# goes back to the pinned state of runbook section 4 (min 1, desired 1, max 1).
# Off by default; a later plan without -var prewarm_at removes both actions.
resource "aws_autoscaling_schedule" "prewarm_up" {
  count                  = var.prewarm_at == "" ? 0 : 1
  scheduled_action_name  = "${var.project_name}-prewarm-up"
  autoscaling_group_name = aws_autoscaling_group.agents.name
  start_time             = var.prewarm_at
  min_size               = var.prewarm_workers
  desired_capacity       = var.prewarm_workers
  max_size               = 3
}

resource "aws_autoscaling_schedule" "prewarm_down" {
  count                  = var.prewarm_at == "" ? 0 : 1
  scheduled_action_name  = "${var.project_name}-prewarm-down"
  autoscaling_group_name = aws_autoscaling_group.agents.name
  start_time             = var.prewarm_at == "" ? null : timeadd(var.prewarm_at, "30m")
  min_size               = 1
  desired_capacity       = 1
  max_size               = 1
}
