data "aws_partition" "current" {}
data "aws_region" "current" {}
data "aws_caller_identity" "current" {}

locals {
  partition = data.aws_partition.current.partition
  region    = data.aws_region.current.region
  account   = data.aws_caller_identity.current.account_id
  name      = "${var.name_prefix}-media"
  # image_uri is <registry>/<repository>@sha256:<digest>
  repository_arn = "arn:${local.partition}:ecr:${local.region}:${local.account}:repository/${regex("^[^/]+/([^@:]+)", var.image_uri)[0]}"
}

resource "aws_ecs_cluster" "this" {
  # checkov:skip=CKV_AWS_224: ECS Exec is never used on the media task, and customer-managed keys are excluded by the idle cost rule
  name = local.name

  setting {
    name  = "containerInsights"
    value = "disabled"
  }

  configuration {
    execute_command_configuration {
      logging = "DEFAULT"
    }
  }
}

resource "aws_cloudwatch_log_group" "this" {
  # checkov:skip=CKV_AWS_158: no customer-managed keys (idle cost rule); CloudWatch Logs encrypts at rest with its own key
  name              = "/ecs/${local.name}"
  retention_in_days = 30
}

resource "aws_security_group" "task" {
  name        = "${local.name}-task"
  description = "Media task: no inbound, all outbound through the NAT instance"
  vpc_id      = var.vpc_id

  egress {
    description = "S3 and AWS endpoints"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_ecs_task_definition" "this" {
  family                   = local.name
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "1024"
  memory                   = "2048"
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn
  # The live worker-long names this revision until the alias moves. Deregistering
  # it on apply makes ECS refuse new tasks, so a stopped or rolled-back release
  # would break video processing (DevOps upgrade R1).
  skip_destroy = true

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "ARM64"
  }

  # Writable scratch for the encoder, so the root filesystem can stay read-only.
  volume {
    name = "scratch"
  }

  container_definitions = jsonencode([{
    name      = "media"
    image     = var.image_uri
    essential = true
    # The backend image's one-shot task role (backend/docker-entrypoint.sh).
    command = ["agent"]
    # Lambda sets AWS_REGION itself and refuses it in a function's variables; set here so the task never falls to the code's default.
    environment            = [for k, v in merge(var.environment, { AWS_REGION = local.region }) : { name = k, value = v }]
    readonlyRootFilesystem = true
    mountPoints            = [{ sourceVolume = "scratch", containerPath = "/tmp", readOnly = false }]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.this.name
        awslogs-region        = local.region
        awslogs-stream-prefix = "media"
      }
    }
  }])
}
