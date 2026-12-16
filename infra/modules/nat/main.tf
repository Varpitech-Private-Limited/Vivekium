data "aws_region" "current" {}

data "aws_partition" "current" {}

data "aws_caller_identity" "current" {}

data "aws_ssm_parameter" "al2023_arm64" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64"
}

# The NAT replaces itself (owner decision 2026-12-16, W-33): an Auto Scaling
# group of one across both public subnets. Each new instance takes the Elastic
# IP (Google's SMTP relay allowlists it, docs/operations/EMAIL_DELIVERY.md) and
# the private default route, then checks its own forwarding every minute,
# publishes NatForwarding, and asks to be replaced when forwarding breaks.
locals {
  partition = data.aws_partition.current.partition
  region    = data.aws_region.current.region
  account   = data.aws_caller_identity.current.account_id
  name      = "${var.name_prefix}-nat"
  namespace = "Vivekium/${var.name_prefix}"
}

resource "aws_security_group" "this" {
  name        = local.name
  description = "NAT instance: forwards traffic from inside the VPC to the internet"
  vpc_id      = var.vpc_id

  ingress {
    description = "All traffic from inside the VPC"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = [var.vpc_cidr]
  }

  egress {
    description = "Forwarded traffic to the internet"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = local.name }
}

# The single instance and its route left Terraform on 2026-12-16 without being
# destroyed: the old instance keeps forwarding until the group's first instance
# takes the route and the address over, so the change has no egress gap.
# Terminate the old instance by hand afterwards (docs/operations/ALARM_RUNBOOK.md#nat-not-forwarding).
removed {
  from = aws_instance.this
  lifecycle {
    destroy = false
  }
}

removed {
  from = aws_route.default
  lifecycle {
    destroy = false
  }
}

resource "aws_eip" "this" {
  # checkov:skip=CKV2_AWS_19: the running NAT instance associates the address to itself at boot (user_data), which Terraform cannot see
  domain = "vpc"

  tags = { Name = local.name }

  # The running instance associates the address to itself at boot.
  lifecycle {
    ignore_changes = [instance, network_interface, associate_with_private_ip]
  }
}

data "aws_iam_policy_document" "trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "this" {
  name                 = "vivekium-wl-${local.name}"
  assume_role_policy   = data.aws_iam_policy_document.trust.json
  permissions_boundary = var.permissions_boundary_arn
}

data "aws_iam_policy_document" "takeover" {
  statement {
    sid     = "TakeTheDefaultRoute"
    actions = ["ec2:CreateRoute", "ec2:ReplaceRoute"]
    resources = [
      for id in var.private_route_table_ids : "arn:${local.partition}:ec2:${local.region}:${local.account}:route-table/${id}"
    ]
  }

  statement {
    sid       = "ReadTheRoutes"
    actions   = ["ec2:DescribeRouteTables"]
    resources = ["*"]
  }

  statement {
    sid     = "TakeTheAddress"
    actions = ["ec2:AssociateAddress"]
    resources = [
      "arn:${local.partition}:ec2:${local.region}:${local.account}:elastic-ip/${aws_eip.this.allocation_id}",
      "arn:${local.partition}:ec2:${local.region}:${local.account}:network-interface/*",
      "arn:${local.partition}:ec2:${local.region}:${local.account}:instance/*",
    ]
  }

  statement {
    sid       = "ForwardOnItsOwnInstance"
    actions   = ["ec2:ModifyInstanceAttribute"]
    resources = ["arn:${local.partition}:ec2:${local.region}:${local.account}:instance/*"]
    condition {
      test     = "StringEquals"
      variable = "aws:ResourceTag/Name"
      values   = [local.name]
    }
  }

  statement {
    sid       = "AskToBeReplaced"
    actions   = ["autoscaling:SetInstanceHealth"]
    resources = ["arn:${local.partition}:autoscaling:${local.region}:${local.account}:autoScalingGroup:*:autoScalingGroupName/${local.name}"]
  }

  statement {
    sid       = "PublishForwarding"
    actions   = ["cloudwatch:PutMetricData"]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "cloudwatch:namespace"
      values   = [local.namespace]
    }
  }
}

resource "aws_iam_role_policy" "takeover" {
  name   = "take-over-and-report"
  role   = aws_iam_role.this.id
  policy = data.aws_iam_policy_document.takeover.json
}

resource "aws_iam_instance_profile" "this" {
  name = "vivekium-${local.name}"
  role = aws_iam_role.this.name
}

resource "aws_launch_template" "this" {
  # checkov:skip=CKV_AWS_88: a NAT instance needs a public address; the auto-assigned one lets dnf work at boot before the Elastic IP moves over
  name                   = local.name
  image_id               = coalesce(var.ami_id, data.aws_ssm_parameter.al2023_arm64.insecure_value)
  instance_type          = var.instance_type
  ebs_optimized          = true
  update_default_version = true

  user_data = base64encode(templatefile("${path.module}/user_data.sh.tftpl", {
    vpc_cidr        = var.vpc_cidr
    allocation_id   = aws_eip.this.allocation_id
    public_ip       = aws_eip.this.public_ip
    route_table_ids = join(" ", var.private_route_table_ids)
    group_name      = local.name
    namespace       = local.namespace
  }))

  iam_instance_profile {
    arn = aws_iam_instance_profile.this.arn
  }

  network_interfaces {
    # The auto-assigned address lets dnf work at boot before the Elastic IP moves over.
    associate_public_ip_address = true
    security_groups             = [aws_security_group.this.id]
    delete_on_termination       = true
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  monitoring {
    enabled = false
  }

  block_device_mappings {
    device_name = "/dev/xvda"
    ebs {
      encrypted   = true
      volume_type = "gp3"
    }
  }

  tag_specifications {
    resource_type = "instance"
    tags          = { Name = local.name }
  }

  tag_specifications {
    resource_type = "volume"
    tags          = { Name = local.name }
  }
}

resource "aws_autoscaling_group" "this" {
  name                = local.name
  min_size            = 1
  max_size            = 1
  desired_capacity    = 1
  vpc_zone_identifier = var.public_subnet_ids
  health_check_type   = "EC2"
  # dnf on a t4g.nano takes minutes; the instance is not judged before it can forward.
  health_check_grace_period = 420

  launch_template {
    id      = aws_launch_template.this.id
    version = aws_launch_template.this.latest_version
  }

  # A changed image or script rolls a new instance in BEFORE the old one goes:
  # the new one takes the route and the address, then the old one is ended.
  instance_refresh {
    strategy = "Rolling"
    preferences {
      min_healthy_percentage = 100
      max_healthy_percentage = 200
      instance_warmup        = 420
    }
  }

  tag {
    key                 = "Name"
    value               = local.name
    propagate_at_launch = true
  }

  depends_on = [aws_iam_role_policy.takeover]
}

# Published by the instance every minute: 1 while it forwards for the VPC, 0 when
# it does not. No data means no NAT at all, which is the same alarm.
resource "aws_cloudwatch_metric_alarm" "forwarding" {
  alarm_name          = "${local.name}-not-forwarding"
  alarm_description   = "The NAT instance is not forwarding traffic from the private subnets (or is not running). Every AWS and vendor call from the functions fails. Runbook: docs/operations/ALARM_RUNBOOK.md#nat-not-forwarding"
  namespace           = local.namespace
  metric_name         = "NatForwarding"
  statistic           = "Minimum"
  period              = 60
  evaluation_periods  = 5
  datapoints_to_alarm = 3
  comparison_operator = "LessThanThreshold"
  threshold           = 1
  treat_missing_data  = "breaching"
  alarm_actions       = [var.alarm_topic_arn]
  ok_actions          = [var.alarm_topic_arn]
}
