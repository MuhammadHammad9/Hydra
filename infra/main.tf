# Tap Storm infrastructure: a small VPC, a k3s Kubernetes cluster (1 fixed server +
# 1-3 workers in an Auto Scaling Group), an Application Load Balancer, and an S3 results bucket.

terraform {
  required_version = ">= 1.5"
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 5.0" }
    tls    = { source = "hashicorp/tls", version = "~> 4.0" }
    local  = { source = "hashicorp/local", version = "~> 2.5" }
    random = { source = "hashicorp/random", version = "~> 3.6" }
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = { Project = var.project_name, ManagedBy = "Terraform" }
  }
}

# ---------------------------------------------------------------- lookups
# Only use Availability Zones that actually offer the instance type
# (one us-east-1 zone does not offer t3).
data "aws_ec2_instance_type_offerings" "here" {
  location_type = "availability-zone"
  filter {
    name   = "instance-type"
    values = [var.instance_type]
  }
}

data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"] # Canonical
  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }
  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

locals {
  azs      = slice(sort(data.aws_ec2_instance_type_offerings.here.locations), 0, 2)
  key_file = "${var.project_name}-key.pem"
  # Learner Lab cannot create IAM roles: pass its existing profile instead.
  create_iam       = var.existing_instance_profile == ""
  instance_profile = local.create_iam ? aws_iam_instance_profile.nodes[0].name : var.existing_instance_profile
}

# ---------------------------------------------------------------- network (Week 5)
resource "aws_vpc" "main" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = "${var.project_name}-vpc" }
}

resource "aws_internet_gateway" "igw" {
  vpc_id = aws_vpc.main.id
  tags   = { Name = "${var.project_name}-igw" }
}

# Two PUBLIC subnets in two zones. No NAT gateway, to save about $1/day;
# a production cluster would put the nodes in private subnets behind NAT.
resource "aws_subnet" "public" {
  count                   = 2
  vpc_id                  = aws_vpc.main.id
  cidr_block              = cidrsubnet(aws_vpc.main.cidr_block, 8, count.index + 1) # 10.20.1.0/24, 10.20.2.0/24
  availability_zone       = local.azs[count.index]
  map_public_ip_on_launch = true
  tags                    = { Name = "${var.project_name}-public-${count.index + 1}" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.igw.id
  }
  tags = { Name = "${var.project_name}-public-rt" }
}

resource "aws_route_table_association" "public" {
  count          = 2
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

# ---------------------------------------------------------------- security groups (Weeks 4, 9)
resource "aws_security_group" "alb" {
  name        = "${var.project_name}-alb-sg"
  description = "Public HTTP into the load balancer"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "HTTP from anywhere"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "nodes" {
  name        = "${var.project_name}-nodes-sg"
  description = "k3s nodes: HTTP only from the ALB, admin only from my IP"
  vpc_id      = aws_vpc.main.id

  ingress {
    description     = "HTTP from the load balancer only"
    from_port       = 80
    to_port         = 80
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }
  ingress {
    description = "SSH from my IP"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = compact([var.my_ip_cidr, var.extra_admin_cidr])
  }
  ingress {
    description = "Kubernetes API (kubectl) from my IP"
    from_port   = 6443
    to_port     = 6443
    protocol    = "tcp"
    cidr_blocks = compact([var.my_ip_cidr, var.extra_admin_cidr])
  }
  ingress {
    description = "Node to node (k3s API, flannel VXLAN, kubelet)"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    self        = true
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# ---------------------------------------------------------------- SSH key (Lab 10 pattern)
resource "tls_private_key" "ssh" {
  algorithm = "ED25519"
}

resource "aws_key_pair" "ssh" {
  key_name   = "${var.project_name}-key"
  public_key = tls_private_key.ssh.public_key_openssh
}

resource "local_sensitive_file" "private_key" {
  filename        = "${path.module}/${local.key_file}"
  content         = tls_private_key.ssh.private_key_openssh
  file_permission = "0400"
}

# ---------------------------------------------------------------- results bucket (Week 4)
resource "random_id" "suffix" {
  byte_length = 3
}

resource "aws_s3_bucket" "results" {
  bucket        = "${var.project_name}-results-${random_id.suffix.hex}"
  force_destroy = true # lets terraform destroy delete it even with result files inside
}

resource "aws_s3_bucket_public_access_block" "results" {
  bucket                  = aws_s3_bucket.results.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# ---------------------------------------------------------------- IAM role for the nodes (Lab 3, Week 8)
resource "aws_iam_role" "nodes" {
  count = local.create_iam ? 1 : 0
  name  = "${var.project_name}-node-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

# Least privilege: the cluster may only WRITE result files into results/ of one bucket.
resource "aws_iam_role_policy" "write_results" {
  count = local.create_iam ? 1 : 0
  name  = "write-round-results"
  role  = aws_iam_role.nodes[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid      = "WriteRoundResults"
      Effect   = "Allow"
      Action   = ["s3:PutObject"]
      Resource = "${aws_s3_bucket.results.arn}/results/*"
    }]
  })
}

resource "aws_iam_instance_profile" "nodes" {
  count = local.create_iam ? 1 : 0
  name  = "${var.project_name}-node-profile"
  role  = aws_iam_role.nodes[0].name
}

# ---------------------------------------------------------------- k3s nodes
resource "random_password" "k3s_token" {
  length  = 48
  special = false
}

resource "aws_instance" "server" {
  ami                         = data.aws_ami.ubuntu.id
  instance_type               = var.instance_type
  subnet_id                   = aws_subnet.public[0].id
  vpc_security_group_ids      = [aws_security_group.nodes.id]
  key_name                    = aws_key_pair.ssh.key_name
  iam_instance_profile        = local.instance_profile
  user_data_replace_on_change = true
  user_data = templatefile("${path.module}/userdata-server.sh.tpl", {
    k3s_token = random_password.k3s_token.result
  })

  # Hop limit 2: pods sit one network hop further away than the node,
  # so without this they cannot reach the instance role's credentials.
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 2
  }
  root_block_device {
    volume_size = 20
    volume_type = "gp3"
    tags        = { Name = "${var.project_name}-k3s-server-root", Project = var.project_name, ManagedBy = "Terraform" }
  }
  # The instance profile must exist (and have propagated) before an instance can use it.
  depends_on = [
    aws_route_table_association.public,
    aws_iam_role_policy.write_results,
    aws_iam_instance_profile.nodes,
  ]
  # A newer Ubuntu image must never replace the running control plane on a later apply (R-17).
  lifecycle {
    ignore_changes = [ami]
  }
  tags = { Name = "${var.project_name}-k3s-server" }
}

# ---------------------------------------------------------------- load balancer (Weeks 6, 9)
resource "aws_lb" "main" {
  name               = "${var.project_name}-alb"
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = aws_subnet.public[*].id
  idle_timeout       = 120 # keeps the board's live stream open
}

resource "aws_lb_target_group" "nodes" {
  name                 = "${var.project_name}-tg"
  port                 = 80
  protocol             = "HTTP"
  vpc_id               = aws_vpc.main.id
  target_type          = "instance"
  deregistration_delay = 10

  health_check {
    path                = "/api/health"
    matcher             = "200"
    interval            = 10
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 2
  }
}

resource "aws_lb_target_group_attachment" "server" {
  target_group_arn = aws_lb_target_group.nodes.arn
  target_id        = aws_instance.server.id
  port             = 80
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.main.arn
  port              = 80
  protocol          = "HTTP"
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.nodes.arn
  }
}

# ---------------------------------------------------------------- worker machines (Week 6)
# The server stays one fixed EC2 instance (it runs the control plane).
# Workers come from a launch template and live in an Auto Scaling Group.
resource "aws_launch_template" "agent" {
  name_prefix            = "${var.project_name}-agent-"
  image_id               = data.aws_ami.ubuntu.id
  instance_type          = var.instance_type
  key_name               = aws_key_pair.ssh.key_name
  vpc_security_group_ids = [aws_security_group.nodes.id]

  iam_instance_profile {
    name = local.instance_profile
  }
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 2
  }
  monitoring {
    enabled = true # 1-minute CPU metrics, so the scaling alarm reacts in about 3 minutes
  }
  block_device_mappings {
    device_name = "/dev/sda1" # root device of Ubuntu AMIs
    ebs {
      volume_size           = 20
      volume_type           = "gp3"
      delete_on_termination = true
    }
  }
  user_data = base64encode(templatefile("${path.module}/userdata-agent.sh.tpl", {
    k3s_token = random_password.k3s_token.result
    server_ip = aws_instance.server.private_ip
  }))
  tag_specifications {
    resource_type = "instance"
    tags          = { Name = "${var.project_name}-k3s-agent", Role = "k3s-agent", Project = var.project_name, ManagedBy = "Terraform" }
  }
  # default_tags do not reach what the Auto Scaling Group launches, so tag the volumes here.
  tag_specifications {
    resource_type = "volume"
    tags          = { Name = "${var.project_name}-k3s-agent-root", Project = var.project_name, ManagedBy = "Terraform" }
  }
}

resource "aws_autoscaling_group" "agents" {
  name                      = "${var.project_name}-agents"
  vpc_zone_identifier       = aws_subnet.public[*].id
  min_size                  = 1
  desired_capacity          = 1
  max_size                  = 3
  health_check_type         = "EC2" # not "ELB": see the table above
  health_check_grace_period = 300
  default_instance_warmup   = 180
  target_group_arns         = [aws_lb_target_group.nodes.arn] # the ASG registers each worker in the ALB

  launch_template {
    id      = aws_launch_template.agent.id
    version = aws_launch_template.agent.latest_version
  }
  depends_on = [
    aws_route_table_association.public,
    aws_iam_role_policy.write_results,
    aws_iam_instance_profile.nodes,
  ]
}

resource "aws_autoscaling_policy" "agents_cpu" {
  name                   = "keep-worker-cpu-near-60"
  autoscaling_group_name = aws_autoscaling_group.agents.name
  policy_type            = "TargetTrackingScaling"
  target_tracking_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ASGAverageCPUUtilization"
    }
    target_value = 60
  }
}
