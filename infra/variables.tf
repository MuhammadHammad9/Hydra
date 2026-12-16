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

variable "enable_season_lambda" {
  description = "D-060: run a Lambda function on each saved round that updates season/season.json. Needs IAM (off in Learner Lab)."
  type        = bool
  default     = true
}
