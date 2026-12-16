# Account-level detection and configuration record (W-36, INF-13). They live in
# bootstrap beside the trail for the same reason: the release role is denied
# every change to them (release_guardrails, NoSecurityServiceTampering).
#
# Smallest cost: GuardDuty in the home region with its default data sources
# only (no EKS, malware-scan or Lambda network add-ons); Config records a short
# list of security-relevant resource types once a day, with no Config rules.

# ── GuardDuty ────────────────────────────────────────────────────────────────

resource "aws_guardduty_detector" "this" {
  # checkov:skip=CKV2_AWS_3: one account, one region (ap-south-1); there is no AWS Organization to enable it across
  enable                       = true
  finding_publishing_frequency = "SIX_HOURS"
}

# Findings of severity 4 (MEDIUM) and above go to an email topic of their own.
resource "aws_sns_topic" "security" {
  # checkov:skip=CKV_AWS_26: EventBridge cannot publish to a topic under the AWS-managed SNS key, and customer-managed keys are excluded by the idle cost rule
  name = "vivekium-security-alerts"
}

resource "aws_sns_topic_subscription" "security_email" {
  topic_arn = aws_sns_topic.security.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

resource "aws_cloudwatch_event_rule" "guardduty" {
  name        = "vivekium-guardduty-findings"
  description = "GuardDuty findings of MEDIUM severity or higher"

  event_pattern = jsonencode({
    source        = ["aws.guardduty"]
    "detail-type" = ["GuardDuty Finding"]
    detail        = { severity = [{ numeric = [">=", 4] }] }
  })
}

resource "aws_cloudwatch_event_target" "guardduty" {
  rule = aws_cloudwatch_event_rule.guardduty.name
  arn  = aws_sns_topic.security.arn

  input_transformer {
    input_paths = {
      severity = "$.detail.severity"
      type     = "$.detail.type"
      title    = "$.detail.title"
      id       = "$.detail.id"
      region   = "$.region"
    }
    input_template = "\"GuardDuty severity <severity> in <region>: <title> (<type>), finding <id>\""
  }
}

data "aws_iam_policy_document" "security_topic" {
  statement {
    sid       = "EventBridgePublish"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.security.arn]
    principals {
      type        = "Service"
      identifiers = ["events.amazonaws.com"]
    }
    condition {
      test     = "ArnEquals"
      variable = "aws:SourceArn"
      values   = [aws_cloudwatch_event_rule.guardduty.arn]
    }
  }
}

resource "aws_sns_topic_policy" "security" {
  arn    = aws_sns_topic.security.arn
  policy = data.aws_iam_policy_document.security_topic.json
}

# ── AWS Config ───────────────────────────────────────────────────────────────

resource "aws_s3_bucket" "config" {
  # checkov:skip=CKV2_AWS_62: nothing consumes Config object events
  # checkov:skip=CKV_AWS_145: SSE-S3 on purpose; a customer-managed key bills monthly while idle (idle cost rule) and the bucket holds resource configuration, not personal data
  # checkov:skip=CKV_AWS_18: access logging of an audit bucket nobody reads would cost more than it shows
  bucket = "vivekium-config-${local.account_id}"
}

resource "aws_s3_bucket_public_access_block" "config" {
  bucket                  = aws_s3_bucket.config.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "config" {
  bucket = aws_s3_bucket.config.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "config" {
  bucket = aws_s3_bucket.config.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "config" {
  bucket = aws_s3_bucket.config.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "config" {
  bucket = aws_s3_bucket.config.id

  depends_on = [aws_s3_bucket_versioning.config]

  rule {
    id     = "expire-after-ninety-days"
    status = "Enabled"
    filter {}
    expiration {
      days = 90
    }
    noncurrent_version_expiration {
      noncurrent_days = 90
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}

data "aws_iam_policy_document" "config_bucket" {
  statement {
    sid       = "TlsOnly"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.config.arn, "${aws_s3_bucket.config.arn}/*"]
    principals {
      type        = "*"
      identifiers = ["*"]
    }
    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "config" {
  bucket = aws_s3_bucket.config.id
  policy = data.aws_iam_policy_document.config_bucket.json
}

data "aws_iam_policy_document" "config_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["config.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account_id]
    }
  }
}

resource "aws_iam_role" "config" {
  name               = "vivekium-config-recorder"
  description        = "AWS Config: read resource configuration and deliver it to the Config bucket."
  assume_role_policy = data.aws_iam_policy_document.config_trust.json
}

resource "aws_iam_role_policy_attachment" "config_read" {
  role       = aws_iam_role.config.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/service-role/AWS_ConfigRole"
}

data "aws_iam_policy_document" "config_delivery" {
  statement {
    sid       = "DeliverToConfigBucket"
    actions   = ["s3:GetBucketAcl", "s3:ListBucket"]
    resources = [aws_s3_bucket.config.arn]
  }

  statement {
    sid       = "WriteSnapshots"
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.config.arn}/AWSLogs/${local.account_id}/Config/*"]
    condition {
      test     = "StringEquals"
      variable = "s3:x-amz-acl"
      values   = ["bucket-owner-full-control"]
    }
  }
}

resource "aws_iam_role_policy" "config_delivery" {
  name   = "deliver-to-config-bucket"
  role   = aws_iam_role.config.id
  policy = data.aws_iam_policy_document.config_delivery.json
}

resource "aws_config_configuration_recorder" "this" {
  # checkov:skip=CKV2_AWS_48: recording every resource type bills per item; the short security list is the owner cost decision (W-36)
  name     = "vivekium"
  role_arn = aws_iam_role.config.arn

  recording_group {
    all_supported = false
    resource_types = [
      "AWS::CloudFront::Distribution",
      "AWS::EC2::SecurityGroup",
      "AWS::IAM::Policy",
      "AWS::IAM::Role",
      "AWS::RDS::DBCluster",
      "AWS::S3::Bucket",
    ]
  }

  recording_mode {
    recording_frequency = "DAILY"
  }
}

resource "aws_config_delivery_channel" "this" {
  name           = "vivekium"
  s3_bucket_name = aws_s3_bucket.config.id

  depends_on = [aws_config_configuration_recorder.this, aws_s3_bucket_policy.config]
}

resource "aws_config_configuration_recorder_status" "this" {
  # checkov:skip=CKV2_AWS_45: the recorder records the security list on purpose, not all supported types (W-36)
  name       = aws_config_configuration_recorder.this.name
  is_enabled = true

  depends_on = [aws_config_delivery_channel.this]
}
