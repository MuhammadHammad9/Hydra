variable "region" {
  description = "AWS region. us-east-1 is the project region (D-049); every account type has it."
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Prefix for every resource name. Lowercase letters, numbers and hyphens; must be unique."
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{2,19}$", var.project_name))
    error_message = "Use 3-20 lowercase letters, numbers or hyphens, e.g. tapstorm-ali."
  }
}

variable "my_ip_cidr" {
  description = "Your public IPv4 address with /32, e.g. 1.2.3.4/32 (find it with: curl -4 ifconfig.me)."
  type        = string
  validation {
    condition     = can(regex("^[0-9]{1,3}(\\.[0-9]{1,3}){3}/32$", var.my_ip_cidr)) && can(cidrhost(var.my_ip_cidr, 0))
    error_message = "Give an IPv4 address ending in /32, e.g. 121.52.10.20/32."
  }
}

variable "extra_admin_cidr" {
  description = "Optional second /32 for SSH and kubectl, for a connection that leaves from two addresses (D-059)."
  type        = string
  default     = ""
  validation {
    condition     = var.extra_admin_cidr == "" || (can(regex("^[0-9]{1,3}(\\.[0-9]{1,3}){3}/32$", var.extra_admin_cidr)) && can(cidrhost(var.extra_admin_cidr, 0)))
    error_message = "Leave empty, or give one IPv4 address ending in /32."
  }
}

variable "instance_type" {
  description = "Size of both Kubernetes nodes. t3.small = 2 vCPU, 2 GiB."
  type        = string
  default     = "t3.small" # D-050: cheapest Free-plan type that runs k3s
}

variable "existing_instance_profile" {
  description = "Leave empty to create a least-privilege role. In AWS Academy Learner Lab set it to LabInstanceProfile."
  type        = string
  default     = ""
}

variable "alert_email" {
  description = "D-062: optional address for alarm emails (SNS asks it to confirm once). Pass with -var or tfvars; never commit it."
  type        = string
  default     = ""
  sensitive   = true
  validation {
    condition     = var.alert_email == "" || can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.alert_email))
    error_message = "Leave empty, or give one email address."
  }
}

variable "game_threshold_ms" {
  description = "D-062: the game's p95 threshold (THRESHOLD_MS, D-038), drawn as a line on the dashboard's latency graph."
  type        = number
  default     = 500
  validation {
    condition     = var.game_threshold_ms >= 50 && var.game_threshold_ms <= 10000
    error_message = "Give a threshold between 50 and 10000 ms."
  }
}

variable "prewarm_at" {
  description = "D-062: optional flash-sale pre-warm. An RFC3339 UTC time such as 2026-12-21T09:00:00Z (in the future) raises the worker group to prewarm_workers then, and puts it back to 1 thirty minutes later. Empty = off."
  type        = string
  default     = ""
  validation {
    condition     = var.prewarm_at == "" || (can(regex("^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$", var.prewarm_at)) && can(timeadd(var.prewarm_at, "30m")))
    error_message = "Leave empty, or give a UTC time like 2026-12-21T09:00:00Z."
  }
}

variable "prewarm_workers" {
  description = "D-062: workers to have running from prewarm_at (1 to 3, the group's maximum)."
  type        = number
  default     = 2
  validation {
    condition     = var.prewarm_workers >= 1 && var.prewarm_workers <= 3 && floor(var.prewarm_workers) == var.prewarm_workers
    error_message = "Give a whole number from 1 to 3."
  }
}

variable "enable_season_lambda" {
  description = "D-060: run a Lambda function on each saved round that updates season/season.json. Needs IAM (off in Learner Lab)."
  type        = bool
  default     = true
}
