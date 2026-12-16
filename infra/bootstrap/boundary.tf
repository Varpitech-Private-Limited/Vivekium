# The ceiling for every role the release role creates. A workload role can never
# do more than this, whatever policy is attached to it, so a release cannot mint
# an administrator. The real, narrow grant per function lives in that function's
# own policy (DEVOPS_DELIVERY section 9: one narrow role per function).
#
# This lists data-plane verbs only. There is no iam:*, no organizations:*, and no
# way to create a user, a key or a role from inside the workload.
data "aws_iam_policy_document" "workload_boundary" {
  # checkov:skip=CKV_AWS_107: a permissions boundary caps and never grants; each workload role carries its own narrow policy
  # checkov:skip=CKV_AWS_108: a permissions boundary caps and never grants; each workload role carries its own narrow policy
  statement {
    sid    = "WorkloadDataPlane"
    effect = "Allow"
    actions = [
      "bedrock:Converse",
      "bedrock:ConverseStream",
      "bedrock:GetInferenceProfile",
      "bedrock:InvokeModel",
      "bedrock:InvokeModelWithResponseStream",
      # The NAT instance takes the default route and its address and asks for
      # its own replacement (owner decision 2026-12-16, W-33).
      "autoscaling:SetInstanceHealth",
      "cloudwatch:PutMetricData",
      "dynamodb:BatchGetItem",
      "dynamodb:BatchWriteItem",
      "dynamodb:ConditionCheckItem",
      "dynamodb:DeleteItem",
      "dynamodb:DescribeTable",
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:Query",
      "dynamodb:Scan",
      "dynamodb:UpdateItem",
      "ec2:AssignPrivateIpAddresses",
      "ec2:AssociateAddress",
      "ec2:CreateNetworkInterface",
      "ec2:CreateRoute",
      "ec2:DeleteNetworkInterface",
      "ec2:DescribeNetworkInterfaces",
      "ec2:DescribeRouteTables",
      "ec2:ModifyInstanceAttribute",
      "ec2:ReplaceRoute",
      "ec2:UnassignPrivateIpAddresses",
      "ecr:BatchCheckLayerAvailability",
      "ecr:BatchGetImage",
      "ecr:GetAuthorizationToken",
      "ecr:GetDownloadUrlForLayer",
      "ecs:DescribeTasks",
      "ecs:RunTask",
      "ecs:StopTask",
      "kms:Decrypt",
      "kms:DescribeKey",
      "kms:Encrypt",
      "kms:GenerateDataKey*",
      "lambda:InvokeFunction",
      "logs:CreateLogGroup",
      "logs:CreateLogStream",
      "logs:PutLogEvents",
      "rds-db:connect",
      "s3:AbortMultipartUpload",
      "s3:DeleteObject",
      "s3:GetBucketLocation",
      "s3:GetObject",
      "s3:GetObjectVersion",
      "s3:ListBucket",
      "s3:ListBucketMultipartUploads",
      "s3:ListMultipartUploadParts",
      "s3:PutObject",
      "scheduler:CreateSchedule",
      "scheduler:DeleteSchedule",
      "secretsmanager:DescribeSecret",
      "secretsmanager:GetSecretValue",
      "ses:SendEmail",
      "ses:SendRawEmail",
      "ssm:GetParameter",
      "ssm:GetParameters",
      "ssm:GetParametersByPath",
      "sns:Publish",
      "sqs:ChangeMessageVisibility",
      "sqs:DeleteMessage",
      "sqs:GetQueueAttributes",
      "sqs:GetQueueUrl",
      "sqs:ReceiveMessage",
      "sqs:SendMessage",
      "transcribe:GetTranscriptionJob",
      "transcribe:StartStreamTranscription",
      "transcribe:StartStreamTranscriptionWebSocket",
      "transcribe:StartTranscriptionJob",
    ]
    resources = ["*"]
  }

  statement {
    sid       = "PassWorkloadRolesOnly"
    effect    = "Allow"
    actions   = ["iam:PassRole"]
    resources = [local.workload_role]

    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["ecs-tasks.amazonaws.com", "scheduler.amazonaws.com"]
    }
  }

  statement {
    sid    = "OnlyApprovedRegions"
    effect = "Deny"
    not_actions = [
      "iam:*",
      "sts:*",
    ]
    resources = ["*"]

    condition {
      test     = "StringNotEquals"
      variable = "aws:RequestedRegion"
      values   = var.allowed_regions
    }
  }
}

resource "aws_iam_policy" "workload_boundary" {
  name        = "vivekium-workload-boundary"
  description = "Permissions boundary for every role the release pipeline creates."
  policy      = data.aws_iam_policy_document.workload_boundary.json
}
