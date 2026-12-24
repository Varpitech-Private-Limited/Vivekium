data "aws_iam_policy_document" "trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "this" {
  for_each             = local.functions
  name                 = substr("vivekium-wl-${var.name_prefix}-${each.key}", 0, 64)
  assume_role_policy   = data.aws_iam_policy_document.trust.json
  permissions_boundary = var.permissions_boundary_arn
}

locals {
  queue_arns  = [for q in var.queues : q.arn]
  object_arns = [for arn in values(var.bucket_arns) : "${arn}/*"]
  bedrock_arns = [
    "arn:${local.partition}:bedrock:*::foundation-model/*",
    "arn:${local.partition}:bedrock:${local.region}:${local.account}:inference-profile/*",
  ]
}

# All three: write own logs, attach own VPC interface.
data "aws_iam_policy_document" "base" {
  for_each = local.functions

  statement {
    sid       = "OwnLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.this[each.key].arn}:*"]
  }

  statement {
    sid = "VpcInterface"
    actions = [
      "ec2:AssignPrivateIpAddresses",
      "ec2:CreateNetworkInterface",
      "ec2:DeleteNetworkInterface",
      "ec2:DescribeNetworkInterfaces",
      "ec2:UnassignPrivateIpAddresses",
    ]
    resources = ["*"]
  }
}

# api and worker: database, table, files, models, queue sends. web and migrate touch none of it.
data "aws_iam_policy_document" "data" {
  statement {
    sid     = "OwnParameters"
    actions = ["ssm:GetParametersByPath"]
    # IAM matches the path exactly as it is asked for, and the loader passes the
    # trailing slash: without that form every function failed to start (2026-12-10).
    resources = [
      "arn:${local.partition}:ssm:${local.region}:${local.account}:parameter${trimsuffix(var.parameter_path, "/")}",
      "arn:${local.partition}:ssm:${local.region}:${local.account}:parameter${var.parameter_path}",
    ]
  }

  statement {
    sid       = "DatabaseIamAuth"
    actions   = ["rds-db:connect"]
    resources = ["arn:${local.partition}:rds-db:${local.region}:${local.account}:dbuser:${var.db_cluster_resource_id}/*"]
  }

  statement {
    sid = "Table"
    actions = [
      "dynamodb:BatchGetItem",
      "dynamodb:BatchWriteItem",
      "dynamodb:ConditionCheckItem",
      "dynamodb:DeleteItem",
      "dynamodb:DescribeTable",
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:Query",
      "dynamodb:UpdateItem",
    ]
    resources = [var.table_arn, "${var.table_arn}/index/*"]
  }

  statement {
    sid = "Objects"
    actions = [
      "s3:AbortMultipartUpload",
      "s3:DeleteObject",
      "s3:GetObject",
      "s3:ListMultipartUploadParts",
      "s3:PutObject",
    ]
    resources = local.object_arns
  }

  statement {
    sid       = "Buckets"
    actions   = ["s3:ListBucket"]
    resources = values(var.bucket_arns)
  }

  statement {
    sid       = "Models"
    actions   = ["bedrock:Converse", "bedrock:ConverseStream", "bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]
    resources = local.bedrock_arns
  }

  statement {
    sid       = "Enqueue"
    actions   = ["sqs:GetQueueUrl", "sqs:SendMessage"]
    resources = local.queue_arns
  }
}

# both workers: consume the queues and send mail.
data "aws_iam_policy_document" "worker" {
  statement {
    sid = "Consume"
    actions = [
      "sqs:ChangeMessageVisibility",
      "sqs:DeleteMessage",
      "sqs:GetQueueAttributes",
      "sqs:ReceiveMessage",
    ]
    resources = local.queue_arns
  }

  # sesv2 SendEmail with raw content is authorised as ses:SendRawEmail (AWS
  # refused it live with ses:SendEmail alone), on the From identity and the
  # configuration set; the platform domain only.
  statement {
    sid       = "SendMail"
    actions   = ["ses:SendEmail", "ses:SendRawEmail"]
    resources = var.mail_resource_arns
  }

  # While the SES account is in the sandbox, SES also authorises the send
  # against each RECIPIENT's identity ARN, verified or not (refused live
  # 2026-12-11 on identity/<recipient>; docs/history/verification/EMAIL_DELIVERY_2026-12-14.md).
  # So any identity of this account and region, but only when the From is one
  # of the platform senders: the sender stays pinned, only the recipient varies.
  statement {
    sid       = "SandboxRecipients"
    actions   = ["ses:SendEmail", "ses:SendRawEmail"]
    resources = ["arn:${local.partition}:ses:${local.region}:${local.account}:identity/*"]
    condition {
      test     = "StringEquals"
      variable = "ses:FromAddress"
      values   = var.mail_from_addresses
    }
  }
}

# migrate only: the master secret, to run DDL. The applications sign in as the
# IAM user `vivekium_app` (DatabaseIamAuth above) and never see a password.
data "aws_iam_policy_document" "migrate" {
  statement {
    sid     = "OwnParameters"
    actions = ["ssm:GetParametersByPath"]
    resources = [
      "arn:${local.partition}:ssm:${local.region}:${local.account}:parameter${trimsuffix(var.parameter_path, "/")}",
      "arn:${local.partition}:ssm:${local.region}:${local.account}:parameter${var.parameter_path}",
    ]
  }

  statement {
    sid       = "DatabaseSecret"
    actions   = ["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"]
    resources = [var.db_secret_arn]
  }
}

# worker-long only: start the video task from its queue message, passing its
# two roles to ECS and nothing else (backend/app/workers/container.py).
data "aws_iam_policy_document" "start_media" {
  statement {
    sid       = "StartMediaTask"
    actions   = ["ecs:RunTask"]
    resources = [var.media_task.task_definition_arn]
    condition {
      test     = "ArnEquals"
      variable = "ecs:cluster"
      values   = [var.media_task.cluster_arn]
    }
  }

  statement {
    sid       = "PassMediaRoles"
    actions   = ["iam:PassRole"]
    resources = var.media_task.role_arns
    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["ecs-tasks.amazonaws.com"]
    }
  }
}

# api only: presign the browser's Amazon Transcribe streaming WebSocket. The
# browser opens it with the URL's signature; audio never reaches the backend.
data "aws_iam_policy_document" "voice_stream" {
  statement {
    sid       = "PresignVoiceStream"
    actions   = ["transcribe:StartStreamTranscriptionWebSocket"]
    resources = ["*"]
  }
}

data "aws_iam_policy_document" "combined" {
  for_each = local.functions
  source_policy_documents = compact([
    data.aws_iam_policy_document.base[each.key].json,
    # voice-relay: the api's data access (its parameters, the short-lived store); no Transcribe grant.
    contains(["api", "voice-relay", "worker", "worker-long"], each.key) ? data.aws_iam_policy_document.data.json : "",
    contains(["worker", "worker-long"], each.key) ? data.aws_iam_policy_document.worker.json : "",
    each.key == "worker-long" ? data.aws_iam_policy_document.start_media.json : "",
    each.key == "api" ? data.aws_iam_policy_document.voice_stream.json : "",
    each.key == "migrate" ? data.aws_iam_policy_document.migrate.json : "",
  ])
}

resource "aws_iam_role_policy" "this" {
  for_each = local.functions
  name     = "least-privilege"
  role     = aws_iam_role.this[each.key].id
  policy   = data.aws_iam_policy_document.combined[each.key].json
}
