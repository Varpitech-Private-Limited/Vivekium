data "aws_caller_identity" "current" {}

locals {
  buckets = toset(["uploads", "media", "web_assets"])
  # Browsers PUT to these with signed links.
  signed_upload_buckets = toset(["uploads", "media"])
}

resource "aws_s3_bucket" "this" {
  # checkov:skip=CKV_AWS_145: no customer-managed KMS keys (idle cost); SSE-S3 by contract
  for_each = local.buckets

  # The account id keeps the globally unique name stable per account.
  bucket        = "${var.name_prefix}-${replace(each.key, "_", "-")}-${data.aws_caller_identity.current.account_id}"
  force_destroy = var.force_destroy
}

resource "aws_s3_bucket_public_access_block" "this" {
  for_each = local.buckets

  bucket                  = aws_s3_bucket.this[each.key].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "this" {
  for_each = local.buckets

  bucket = aws_s3_bucket.this[each.key].id

  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "this" {
  for_each = local.buckets

  bucket = aws_s3_bucket.this[each.key].id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "this" {
  for_each = local.buckets

  bucket = aws_s3_bucket.this[each.key].id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "this" {
  for_each = local.buckets

  bucket = aws_s3_bucket.this[each.key].id

  rule {
    id     = "housekeeping"
    status = "Enabled"

    filter {}

    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }

    noncurrent_version_expiration {
      noncurrent_days = 30
    }
  }

  # Direct uploads nobody claimed (task 3.7): the record in the short-lived
  # store expires after a day, so the object can never be used after two.
  dynamic "rule" {
    for_each = each.key == "uploads" ? ["incoming/"] : []
    content {
      id     = "unclaimed-uploads"
      status = "Enabled"

      filter {
        prefix = rule.value
      }

      expiration {
        days = 2
      }

      noncurrent_version_expiration {
        noncurrent_days = 1
      }

      abort_incomplete_multipart_upload {
        days_after_initiation = 1
      }
    }
  }

  # Project originals are deleted once their saved record is read back
  # (services/projects). This catches one whose deletion never succeeded.
  dynamic "rule" {
    for_each = each.key == "uploads" ? ["project-intake/"] : []
    content {
      id     = "abandoned-project-originals"
      status = "Enabled"

      filter {
        prefix = rule.value
      }

      expiration {
        days = 30
      }

      noncurrent_version_expiration {
        noncurrent_days = 1
      }
    }
  }

  # Raw recording segments are an intermediate: the pipeline joins them into the
  # compressed MP4 and deletes them (services/video/processing.py). One that is
  # still here after 30 days belongs to a failed or abandoned recording. No
  # fixed retention exists for kept candidate data (it is removed with its job,
  # V-30), so nothing else expires by age (INF-10).
  dynamic "rule" {
    for_each = each.key == "uploads" ? ["assessment-raw/"] : []
    content {
      id     = "abandoned-raw-recording-segments"
      status = "Enabled"

      filter {
        prefix = rule.value
      }

      expiration {
        days = 30
      }

      abort_incomplete_multipart_upload {
        days_after_initiation = 1
      }
    }
  }

  depends_on = [aws_s3_bucket_versioning.this]
}

resource "aws_s3_bucket_cors_configuration" "this" {
  for_each = local.signed_upload_buckets

  bucket = aws_s3_bucket.this[each.key].id

  cors_rule {
    allowed_methods = ["PUT", "GET"]
    allowed_origins = [var.app_origin]
    allowed_headers = ["*"]
    # Multipart uploads read each part's ETag in the browser.
    expose_headers  = ["ETag"]
    max_age_seconds = 3000
  }
}

data "aws_iam_policy_document" "tls_only" {
  for_each = local.buckets

  statement {
    sid     = "DenyInsecureTransport"
    effect  = "Deny"
    actions = ["s3:*"]
    resources = [
      aws_s3_bucket.this[each.key].arn,
      "${aws_s3_bucket.this[each.key].arn}/*",
    ]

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

# web_assets is left out: a bucket has one policy, and the edge module writes it
# (TLS-only statement from web_assets_tls_policy_json plus the CloudFront grant).
resource "aws_s3_bucket_policy" "this" {
  for_each = local.signed_upload_buckets

  bucket = aws_s3_bucket.this[each.key].id
  policy = data.aws_iam_policy_document.tls_only[each.key].json

  depends_on = [aws_s3_bucket_public_access_block.this]
}

# ── Direct uploads (rebuild phase 3, task 3.7) ───────────────────────────────
# Browsers PUT files to `incoming/<upload id>` in the uploads bucket on links the
# API signs. Storage's object-created event reaches EventBridge, and this rule
# sends the worker's task wire format to the upload-events queue; the worker
# checks the bytes before anything uses them (services/direct_uploads).

resource "aws_s3_bucket_notification" "uploads" {
  bucket      = aws_s3_bucket.this["uploads"].id
  eventbridge = true
}

resource "aws_cloudwatch_event_rule" "upload_arrived" {
  name        = "${var.name_prefix}-upload-arrived"
  description = "A browser upload landed under incoming/: check it"
  event_pattern = jsonencode({
    source      = ["aws.s3"]
    detail-type = ["Object Created"]
    detail = {
      bucket = { name = [aws_s3_bucket.this["uploads"].bucket] }
      object = { key = [{ prefix = "incoming/" }] }
    }
  })
}

resource "aws_cloudwatch_event_target" "upload_arrived" {
  rule = aws_cloudwatch_event_rule.upload_arrived.name
  arn  = var.upload_events_queue.arn

  # Not jsonencode: it escapes < and >, and EventBridge needs the bare
  # placeholder to insert the key as a JSON string.
  input_transformer {
    input_paths    = { key = "$.detail.object.key" }
    input_template = <<-EOT
      {"task": "pickready.verify_direct_upload", "kwargs": {"key": <key>}}
    EOT
  }
}

data "aws_iam_policy_document" "upload_events_queue" {
  statement {
    sid       = "UploadArrivedRule"
    actions   = ["sqs:SendMessage"]
    resources = [var.upload_events_queue.arn]
    principals {
      type        = "Service"
      identifiers = ["events.amazonaws.com"]
    }
    condition {
      test     = "ArnEquals"
      variable = "aws:SourceArn"
      values   = [aws_cloudwatch_event_rule.upload_arrived.arn]
    }
  }
}

resource "aws_sqs_queue_policy" "upload_events" {
  queue_url = var.upload_events_queue.url
  policy    = data.aws_iam_policy_document.upload_events_queue.json
}
