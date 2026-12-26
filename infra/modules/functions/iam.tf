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
  # The relay reads its own path, which holds the Sarvam key alone: never the
  # signing key or another vendor's. The api's read is not recursive, so it
  # never sees this path, and NoRecursiveParameters stops it asking to.
  relay_parameter_path = "${var.parameter_path}voice-relay/"
  # The key-value namespaces the relay process touches (services/voice_relay.py:
  # its sessions, chunks and cool-down, the turn's used, failed and uncertain
  # span marks (VOICE_UNCERTAIN_SPANS); and
  # its events route's rate limit, services/rate_limit.py). Auth sessions,
  # security codes and every other namespace stay out of its reach.
  relay_key_prefixes = ["voice-relay:*", "voice:used:*", "voice:failed:*", "voice:uncertain:*", "ratelimit:voice_relay_events:*"]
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

  # Each loader reads one level (Recursive=False); a recursive read of
  # /vivekium/production/ would also return the webhooks' and the relay's.
  statement {
    sid       = "NoRecursiveParameters"
    effect    = "Deny"
    actions   = ["ssm:GetParametersByPath"]
    resources = ["*"]
    condition {
      test     = "Bool"
      variable = "ssm:Recursive"
      values   = ["true"]
    }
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

# voice-relay only: its own parameter path (the Sarvam key) and its own
# namespaces of the short-lived store, with the item actions
# backend/app/core/kv.py uses. No database, bucket, model or queue: the
# process serves only the relay routes (VOICE_RELAY_ONLY).
data "aws_iam_policy_document" "relay" {
  statement {
    sid     = "OwnParameters"
    actions = ["ssm:GetParametersByPath"]
    resources = [
      "arn:${local.partition}:ssm:${local.region}:${local.account}:parameter${trimsuffix(local.relay_parameter_path, "/")}",
      "arn:${local.partition}:ssm:${local.region}:${local.account}:parameter${local.relay_parameter_path}",
    ]
  }

  statement {
    sid       = "RelaySessions"
    actions   = ["dynamodb:DeleteItem", "dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:Query", "dynamodb:UpdateItem"]
    resources = [var.table_arn]
    condition {
      test     = "ForAllValues:StringLike"
      variable = "dynamodb:LeadingKeys"
      values   = local.relay_key_prefixes
    }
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
    contains(["api", "worker", "worker-long"], each.key) ? data.aws_iam_policy_document.data.json : "",
    each.key == "voice-relay" ? data.aws_iam_policy_document.relay.json : "",
    contains(["worker", "worker-long"], each.key) ? data.aws_iam_policy_document.worker.json : "",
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
