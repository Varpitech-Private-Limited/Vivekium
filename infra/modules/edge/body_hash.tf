data "aws_partition" "current" {}
data "aws_caller_identity" "current" {}

data "aws_region" "edge" {
  provider = aws.us_east_1
}

locals {
  partition      = data.aws_partition.current.partition
  account        = data.aws_caller_identity.current.account_id
  edge_function  = "${var.name_prefix}-edge-body-hash"
  edge_role_name = substr("vivekium-wl-${var.name_prefix}-edge-body-hash", 0, 64)
}

data "archive_file" "body_hash" {
  type        = "zip"
  source_file = "${path.module}/body_hash/index.mjs"
  output_path = "${path.root}/.terraform/edge-body-hash.zip"
}

data "aws_iam_policy_document" "edge_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com", "edgelambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "edge" {
  name                 = local.edge_role_name
  assume_role_policy   = data.aws_iam_policy_document.edge_trust.json
  permissions_boundary = var.permissions_boundary_arn
}

# Replicas log to /aws/lambda/<home region>.<name> in whichever region served the request.
data "aws_iam_policy_document" "edge" {
  statement {
    sid     = "ReplicaLogs"
    actions = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
    resources = [
      "arn:${local.partition}:logs:*:${local.account}:log-group:/aws/lambda/${data.aws_region.edge.region}.${local.edge_function}",
      "arn:${local.partition}:logs:*:${local.account}:log-group:/aws/lambda/${data.aws_region.edge.region}.${local.edge_function}:*",
    ]
  }
}

resource "aws_iam_role_policy" "edge" {
  name   = "replica-logs"
  role   = aws_iam_role.edge.id
  policy = data.aws_iam_policy_document.edge.json
}

resource "aws_lambda_function" "body_hash" {
  # checkov:skip=CKV_AWS_117: Lambda@Edge cannot run in a VPC
  # checkov:skip=CKV_AWS_115: Lambda@Edge does not support reserved concurrency
  # checkov:skip=CKV_AWS_50: Lambda@Edge does not support X-Ray active tracing
  # checkov:skip=CKV_AWS_272: Lambda@Edge does not support code signing; the zip is built by Terraform from the reviewed file in this module
  # checkov:skip=CKV_AWS_116: an origin-request trigger is synchronous; a failure returns an error to the viewer and there is no event to dead-letter
  # checkov:skip=CKV_AWS_173: Lambda@Edge cannot have environment variables
  provider         = aws.us_east_1
  function_name    = local.edge_function
  role             = aws_iam_role.edge.arn
  runtime          = "nodejs22.x"
  handler          = "index.handler"
  filename         = data.archive_file.body_hash.output_path
  source_code_hash = data.archive_file.body_hash.output_base64sha256
  memory_size      = 128
  timeout          = 5
  publish          = true

  depends_on = [aws_iam_role_policy.edge]
}
