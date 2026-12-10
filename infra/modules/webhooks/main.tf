# The webhook receiver (rebuild task 3.10): Razorpay and the inbound-mail relay
# land here through CloudFront. It checks the signature, sends one message to
# its queue and answers; it opens no database, so it runs outside the VPC and
# needs no NAT. Idle cost is zero: a function with no requests bills nothing.

data "aws_partition" "current" {}
data "aws_region" "current" {}
data "aws_caller_identity" "current" {}

locals {
  name      = "${var.name_prefix}-webhooks"
  partition = data.aws_partition.current.partition
  region    = data.aws_region.current.region
  account   = data.aws_caller_identity.current.account_id
}

resource "aws_cloudwatch_log_group" "this" {
  # checkov:skip=CKV_AWS_158: no customer-managed keys (idle cost rule); CloudWatch Logs encrypts at rest with its own key
  name              = "/aws/lambda/${local.name}"
  retention_in_days = var.log_retention_days
}

resource "aws_lambda_function" "this" {
  # checkov:skip=CKV_AWS_115: reserved concurrency would carve out of a small new-account pool
  # checkov:skip=CKV_AWS_50: X-Ray is outside the workload boundary; logs carry the request id
  # checkov:skip=CKV_AWS_117: no database or private resource; SSM and SQS are public endpoints, and a VPC would need the NAT
  # checkov:skip=CKV_AWS_116: the senders retry a 5xx; the queue behind holds the dead-letter queue
  # checkov:skip=CKV_AWS_173: the environment holds names and URLs only; the secrets are read from Parameter Store
  function_name = local.name
  role          = aws_iam_role.this.arn
  package_type  = "Image"
  image_uri     = var.image.uri
  architectures = ["arm64"]
  memory_size   = 512
  timeout       = 10
  publish       = true

  image_config {
    command = ["lambda", "app.workers.entrypoints.webhooks.lambda_handler"]
  }

  environment {
    variables = merge(var.environment, {
      # Its own path, one level below the applications' (`Recursive=False`
      # there), so the api and worker never read these two secrets.
      PARAMETER_PATH = var.parameter_path
      QUEUE_URLS     = jsonencode({ (var.queue_key) = var.queue.url })
      IMAGE_DIGEST   = var.image.digest
    })
  }

  logging_config {
    log_format = "JSON"
    log_group  = aws_cloudwatch_log_group.this.name
  }

  depends_on = [aws_iam_role_policy.this]
}

# The release moves `live` to a tested version; Terraform never does.
resource "aws_lambda_alias" "live" {
  name             = "live"
  function_name    = aws_lambda_function.this.function_name
  function_version = aws_lambda_function.this.version

  lifecycle {
    ignore_changes = [function_version, routing_config]
  }
}

resource "aws_lambda_function_url" "this" {
  function_name      = aws_lambda_function.this.function_name
  qualifier          = aws_lambda_alias.live.name
  authorization_type = "AWS_IAM"
}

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
  name                 = substr("vivekium-wl-${local.name}", 0, 64)
  assume_role_policy   = data.aws_iam_policy_document.trust.json
  permissions_boundary = var.permissions_boundary_arn
}

# Three grants and nothing else: its own logs, its own parameters, one queue.
data "aws_iam_policy_document" "this" {
  statement {
    sid       = "OwnLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.this.arn}:*"]
  }

  statement {
    sid     = "OwnParameters"
    actions = ["ssm:GetParametersByPath"]
    # The loader passes the trailing slash; IAM matches the path as asked.
    resources = [
      "arn:${local.partition}:ssm:${local.region}:${local.account}:parameter${trimsuffix(var.parameter_path, "/")}",
      "arn:${local.partition}:ssm:${local.region}:${local.account}:parameter${var.parameter_path}",
    ]
  }

  statement {
    sid       = "Enqueue"
    actions   = ["sqs:SendMessage"]
    resources = [var.queue.arn]
  }
}

resource "aws_iam_role_policy" "this" {
  name   = "least-privilege"
  role   = aws_iam_role.this.id
  policy = data.aws_iam_policy_document.this.json
}
