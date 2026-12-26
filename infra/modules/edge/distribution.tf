data "aws_cloudfront_cache_policy" "disabled" {
  name = "Managed-CachingDisabled"
}

data "aws_cloudfront_cache_policy" "optimized" {
  name = "Managed-CachingOptimized"
}

data "aws_cloudfront_origin_request_policy" "all_except_host" {
  name = "Managed-AllViewerExceptHostHeader"
}

locals {
  # Equals the api function timeout (120 s) so the edge never answers 504 while
  # the function still runs and commits (INF-05, X-05). The account quota
  # "Response timeout per origin" (L-AECE9FA7) is 120 s, read 2026-12-16.
  origin_read_timeout = 120
  all_methods         = ["DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT"]
  function_origins = {
    api           = var.api_function_url_domain
    web           = var.web_function_url_domain
    webhooks      = var.webhooks_function_url_domain
    "voice-relay" = var.voice_relay_function_url_domain
  }
  function_names = {
    api           = var.api_function_name
    web           = var.web_function_name
    webhooks      = var.webhooks_function_name
    "voice-relay" = var.voice_relay_function_name
  }
  # Razorpay and the inbound-mail relay: the receiver checks and queues (task
  # 3.10). The paths are the ones the api served, so no sender setting changes.
  webhook_paths = [
    "/api/v1/billing/webhook/razorpay",
    "/api/v1/verification/inbound-email",
    "/api/v1/webhooks/gmail",
    "/api/v1/webhooks/graph",
  ]
}

resource "aws_cloudfront_origin_access_control" "lambda" {
  name                              = "${var.name_prefix}-function-urls"
  description                       = "Signs requests to the api, web, webhooks and voice-relay function URLs"
  origin_access_control_origin_type = "lambda"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_cloudfront_origin_access_control" "assets" {
  name                              = "${var.name_prefix}-web-assets"
  description                       = "Reads the web assets bucket"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

# Firebase sign-in needs its query string (apiKey, redirect) and nothing else.
resource "aws_cloudfront_origin_request_policy" "firebase" {
  name    = "${var.name_prefix}-firebase-auth"
  comment = "Query strings only, no cookies or viewer headers"

  cookies_config {
    cookie_behavior = "none"
  }
  headers_config {
    header_behavior = "none"
  }
  query_strings_config {
    query_string_behavior = "all"
  }
}

resource "aws_cloudfront_response_headers_policy" "security" {
  # checkov:skip=CKV_AWS_259: HSTS preload is not set; joining the browser preload list is hard to undo and is the owner's decision
  name = "${var.name_prefix}-security-headers"

  security_headers_config {
    strict_transport_security {
      access_control_max_age_sec = 31536000
      include_subdomains         = true
      override                   = true
    }
    content_type_options {
      override = true
    }
    frame_options {
      frame_option = "DENY"
      override     = true
    }
    referrer_policy {
      referrer_policy = "strict-origin-when-cross-origin"
      override        = true
    }
  }
}

# www to the apex, and the viewer's host on every page and API request (V-51;
# viewer_host/index.js). The API decides from it whether staff may sign in
# (backend/app/core/admin_host.py), so it must stay on both behaviors.
resource "aws_cloudfront_function" "viewer_host" {
  name    = "${var.name_prefix}-viewer-host"
  runtime = "cloudfront-js-2.0"
  comment = "www to apex; x-viewer-host for the web proxy and the api"
  publish = true
  code    = file("${path.module}/viewer_host/index.js")
}

# The staff host is not indexed (viewer_robots/index.js).
resource "aws_cloudfront_function" "viewer_robots" {
  name    = "${var.name_prefix}-viewer-robots"
  runtime = "cloudfront-js-2.0"
  comment = "X-Robots-Tag on the staff host"
  publish = true
  code    = file("${path.module}/viewer_robots/index.js")
}

resource "aws_cloudfront_distribution" "this" {
  # checkov:skip=CKV_AWS_68: WAF is var.enable_waf, off by default (register W-34, waf.tf)
  # checkov:skip=CKV2_AWS_47: no Java in the stack, so no Log4j rule group
  # checkov:skip=CKV_AWS_86: standard logs need a log bucket and bill per request; CloudTrail and function logs cover the questions asked
  # checkov:skip=CKV_AWS_310: each path has one origin; a function URL has no second copy to fail over to
  # checkov:skip=CKV_AWS_305: the web function renders the root path; there is no index object
  # checkov:skip=CKV_AWS_374: candidates and employers may be anywhere; no country is refused
  comment             = var.name_prefix
  enabled             = true
  is_ipv6_enabled     = true
  http_version        = "http2and3"
  price_class         = "PriceClass_200"
  aliases             = var.attach_domain_names ? local.hosts : []
  wait_for_deployment = false
  web_acl_id          = one(aws_wafv2_web_acl.edge[*].arn)

  dynamic "origin" {
    for_each = local.function_origins
    content {
      origin_id                = origin.key
      domain_name              = origin.value
      origin_access_control_id = aws_cloudfront_origin_access_control.lambda.id
      # One attempt: a retried request would run the work a second time.
      connection_attempts = 1

      custom_origin_config {
        http_port              = 80
        https_port             = 443
        origin_protocol_policy = "https-only"
        origin_ssl_protocols   = ["TLSv1.2"]
        origin_read_timeout    = local.origin_read_timeout
      }
    }
  }

  origin {
    origin_id                = "assets"
    domain_name              = var.web_assets_bucket.regional_domain_name
    origin_access_control_id = aws_cloudfront_origin_access_control.assets.id
  }

  origin {
    origin_id   = "firebase"
    domain_name = var.firebase_auth_host

    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "https-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  default_cache_behavior {
    target_origin_id           = "web"
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = local.all_methods
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = data.aws_cloudfront_cache_policy.disabled.id
    origin_request_policy_id   = data.aws_cloudfront_origin_request_policy.all_except_host.id
    response_headers_policy_id = aws_cloudfront_response_headers_policy.security.id
    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.viewer_host.arn
    }
    function_association {
      event_type   = "viewer-response"
      function_arn = aws_cloudfront_function.viewer_robots.arn
    }

    lambda_function_association {
      event_type   = "origin-request"
      lambda_arn   = aws_lambda_function.body_hash.qualified_arn
      include_body = true
    }
  }

  # Before "/api/*": CloudFront takes the first pattern that matches.
  dynamic "ordered_cache_behavior" {
    for_each = local.webhook_paths
    content {
      path_pattern               = ordered_cache_behavior.value
      target_origin_id           = "webhooks"
      viewer_protocol_policy     = "https-only"
      allowed_methods            = local.all_methods
      cached_methods             = ["GET", "HEAD"]
      compress                   = false
      cache_policy_id            = data.aws_cloudfront_cache_policy.disabled.id
      origin_request_policy_id   = data.aws_cloudfront_origin_request_policy.all_except_host.id
      response_headers_policy_id = aws_cloudfront_response_headers_policy.security.id

      function_association {
        event_type   = "viewer-response"
        function_arn = aws_cloudfront_function.viewer_robots.arn
      }

      # Signs the body hash for origin access control; it reads the body and
      # never changes it, so the Razorpay HMAC still covers the bytes sent.
      lambda_function_association {
        event_type   = "origin-request"
        lambda_arn   = aws_lambda_function.body_hash.qualified_arn
        include_body = true
      }
    }
  }

  # The Sarvam relay's NDJSON events (AI_INTERVIEW_DESIGN 7.1), before "/api/*".
  # GET only, never cached; the single-use token is the X-Voice-Token header,
  # which AllViewerExceptHostHeader forwards. A GET has no body to hash. The
  # relay pings every 5 s, well inside the origin read timeout between packets.
  ordered_cache_behavior {
    path_pattern               = "/api/voice-relay/*"
    target_origin_id           = "voice-relay"
    viewer_protocol_policy     = "https-only"
    allowed_methods            = ["GET", "HEAD"]
    cached_methods             = ["GET", "HEAD"]
    compress                   = false
    cache_policy_id            = data.aws_cloudfront_cache_policy.disabled.id
    origin_request_policy_id   = data.aws_cloudfront_origin_request_policy.all_except_host.id
    response_headers_policy_id = aws_cloudfront_response_headers_policy.security.id
    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.viewer_host.arn
    }
    function_association {
      event_type   = "viewer-response"
      function_arn = aws_cloudfront_function.viewer_robots.arn
    }
  }

  ordered_cache_behavior {
    path_pattern               = "/api/*"
    target_origin_id           = "api"
    viewer_protocol_policy     = "redirect-to-https"
    allowed_methods            = local.all_methods
    cached_methods             = ["GET", "HEAD"]
    compress                   = true
    cache_policy_id            = data.aws_cloudfront_cache_policy.disabled.id
    origin_request_policy_id   = data.aws_cloudfront_origin_request_policy.all_except_host.id
    response_headers_policy_id = aws_cloudfront_response_headers_policy.security.id
    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.viewer_host.arn
    }
    function_association {
      event_type   = "viewer-response"
      function_arn = aws_cloudfront_function.viewer_robots.arn
    }

    lambda_function_association {
      event_type   = "origin-request"
      lambda_arn   = aws_lambda_function.body_hash.qualified_arn
      include_body = true
    }
  }

  dynamic "ordered_cache_behavior" {
    for_each = ["/_next/static/*", "/assets/*"]
    content {
      path_pattern               = ordered_cache_behavior.value
      target_origin_id           = "assets"
      viewer_protocol_policy     = "redirect-to-https"
      allowed_methods            = ["GET", "HEAD"]
      cached_methods             = ["GET", "HEAD"]
      compress                   = true
      cache_policy_id            = data.aws_cloudfront_cache_policy.optimized.id
      response_headers_policy_id = aws_cloudfront_response_headers_policy.security.id
      function_association {
        event_type   = "viewer-response"
        function_arn = aws_cloudfront_function.viewer_robots.arn
      }
    }
  }

  dynamic "ordered_cache_behavior" {
    for_each = ["/__/auth/*", "/__/firebase/*"]
    content {
      path_pattern             = ordered_cache_behavior.value
      target_origin_id         = "firebase"
      viewer_protocol_policy   = "https-only"
      allowed_methods          = ["GET", "HEAD", "OPTIONS"]
      cached_methods           = ["GET", "HEAD"]
      compress                 = true
      cache_policy_id          = data.aws_cloudfront_cache_policy.disabled.id
      origin_request_policy_id = aws_cloudfront_origin_request_policy.firebase.id
      function_association {
        event_type   = "viewer-response"
        function_arn = aws_cloudfront_function.viewer_robots.arn
      }
    }
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    acm_certificate_arn      = aws_acm_certificate_validation.wildcard.certificate_arn
    ssl_support_method       = "sni-only"
    minimum_protocol_version = "TLSv1.2_2021"
  }
}

# A function URL behind origin access control needs both grants since October 2025.
resource "aws_lambda_permission" "invoke_url" {
  for_each               = local.function_names
  statement_id           = "cloudfront-invoke-url"
  action                 = "lambda:InvokeFunctionUrl"
  function_name          = each.value
  qualifier              = "live"
  principal              = "cloudfront.amazonaws.com"
  source_arn             = aws_cloudfront_distribution.this.arn
  function_url_auth_type = "AWS_IAM"
}

resource "aws_lambda_permission" "invoke" {
  for_each      = local.function_names
  statement_id  = "cloudfront-invoke"
  action        = "lambda:InvokeFunction"
  function_name = each.value
  qualifier     = "live"
  principal     = "cloudfront.amazonaws.com"
  source_arn    = aws_cloudfront_distribution.this.arn
}

# The storage module's base statements (TLS only) plus CloudFront read: a bucket has one policy.
data "aws_iam_policy_document" "web_assets" {
  source_policy_documents = [var.web_assets_base_policy_json]

  statement {
    sid       = "CloudFrontRead"
    actions   = ["s3:GetObject"]
    resources = ["${var.web_assets_bucket.arn}/*"]
    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "AWS:SourceArn"
      values   = [aws_cloudfront_distribution.this.arn]
    }
  }
}

resource "aws_s3_bucket_policy" "web_assets" {
  bucket = var.web_assets_bucket.id
  policy = data.aws_iam_policy_document.web_assets.json
}
