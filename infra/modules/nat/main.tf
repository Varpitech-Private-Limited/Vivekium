data "aws_region" "current" {}

data "aws_partition" "current" {}

data "aws_ssm_parameter" "al2023_arm64" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64"
}

resource "aws_security_group" "this" {
  name        = "${var.name_prefix}-nat"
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

  tags = { Name = "${var.name_prefix}-nat" }
}

resource "aws_instance" "this" {
  # checkov:skip=CKV_AWS_88: a NAT instance needs a public address; the auto-assigned one lets dnf work at boot before the Elastic IP attaches
  # checkov:skip=CKV2_AWS_41: the contract forbids an IAM role on the NAT instance; it calls no AWS API
  # checkov:skip=CKV_AWS_126: detailed monitoring bills per metric; the 5 minute status checks drive recovery
  ami                         = data.aws_ssm_parameter.al2023_arm64.insecure_value
  instance_type               = var.instance_type
  subnet_id                   = var.public_subnet_id
  vpc_security_group_ids      = [aws_security_group.this.id]
  associate_public_ip_address = true
  source_dest_check           = false
  ebs_optimized               = true
  monitoring                  = false

  user_data = templatefile("${path.module}/user_data.sh.tftpl", { vpc_cidr = var.vpc_cidr })
  # cloud-init runs the script once per instance, so a changed script needs a new instance.
  user_data_replace_on_change = true

  # The "latest" AMI moves on its own; a newer image must not replace the running NAT (2026-12-11 plan drift).
  lifecycle {
    ignore_changes = [ami]
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  root_block_device {
    encrypted   = true
    volume_type = "gp3"
  }

  tags = { Name = "${var.name_prefix}-nat" }
}

resource "aws_eip" "this" {
  domain   = "vpc"
  instance = aws_instance.this.id

  tags = { Name = "${var.name_prefix}-nat" }
}

resource "aws_route" "default" {
  count = length(var.private_route_table_ids)

  route_table_id         = var.private_route_table_ids[count.index]
  destination_cidr_block = "0.0.0.0/0"
  network_interface_id   = aws_instance.this.primary_network_interface_id
}

resource "aws_cloudwatch_metric_alarm" "system" {
  alarm_name          = "${var.name_prefix}-nat-system-check"
  alarm_description   = "NAT instance failed the system status check; EC2 recovers it onto new hardware"
  namespace           = "AWS/EC2"
  metric_name         = "StatusCheckFailed_System"
  dimensions          = { InstanceId = aws_instance.this.id }
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 2
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  alarm_actions = [
    "arn:${data.aws_partition.current.partition}:automate:${data.aws_region.current.region}:ec2:recover",
    var.alarm_topic_arn,
  ]
  ok_actions = [var.alarm_topic_arn]
}

resource "aws_cloudwatch_metric_alarm" "instance" {
  alarm_name          = "${var.name_prefix}-nat-instance-check"
  alarm_description   = "NAT instance failed the instance status check; EC2 reboots it"
  namespace           = "AWS/EC2"
  metric_name         = "StatusCheckFailed_Instance"
  dimensions          = { InstanceId = aws_instance.this.id }
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 3
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  alarm_actions = [
    "arn:${data.aws_partition.current.partition}:automate:${data.aws_region.current.region}:ec2:reboot",
    var.alarm_topic_arn,
  ]
  ok_actions = [var.alarm_topic_arn]
}
