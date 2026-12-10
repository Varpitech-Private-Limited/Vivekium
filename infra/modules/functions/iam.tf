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

# api and worker: database, table, files, models, queue sends. web touches none of it.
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

# worker only: consume the queues and send mail.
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

  statement {
    sid     = "SendMail"
    actions = ["ses:SendEmail", "ses:SendRawEmail"]
    resources = [
      "arn:${local.partition}:ses:${local.region}:${local.account}:identity/*",
      "arn:${local.partition}:ses:${local.region}:${local.account}:configuration-set/*",
    ]
  }
}

# shortcut: the api reads the master secret until phase 3 task 3.3 adds an
# application database user with IAM auth and drops this.
data "aws_iam_policy_document" "api_database_secret" {
  statement {
    sid       = "DatabaseSecret"
    actions   = ["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"]
    resources = [var.db_secret_arn]
  }
}

data "aws_iam_policy_document" "combined" {
  for_each = local.functions
  source_policy_documents = compact([
    data.aws_iam_policy_document.base[each.key].json,
    each.key == "web" ? "" : data.aws_iam_policy_document.data.json,
    each.key == "worker" ? data.aws_iam_policy_document.worker.json : "",
    each.key == "api" ? data.aws_iam_policy_document.api_database_secret.json : "",
  ])
}

resource "aws_iam_role_policy" "this" {
  for_each = local.functions
  name     = "least-privilege"
  role     = aws_iam_role.this[each.key].id
  policy   = data.aws_iam_policy_document.combined[each.key].json
}
