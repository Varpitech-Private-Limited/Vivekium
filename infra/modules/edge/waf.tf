# AWS WAF on the distribution (VULNERABILITY_REPORT INF-04, hardening F6). OFF
# unless var.enable_waf: register W-34 says "No WAF", a web ACL bills every
# month, and the release role has no wafv2 rights yet (infra/bootstrap).
# Enabling it: docs/operations/ALARM_RUNBOOK.md#waf.
#
# Rate and size rules block. The AWS managed groups only COUNT: the common set
# refuses bodies over 8 KB and markup-like text, which a job description, a
# resume form or a coding answer legitimately carries, so read the counts before
# any rule is allowed to refuse a real user.
#
# Upload files go straight to S3 (presigned), never through this distribution,
# and the origin-request function already refuses any body over 1 MB
# (body_hash/index.mjs), so the size rules cover only the two small app limits.
locals {
  # Per client IP, per 5 minutes. A college lab sits behind one address, so
  # these are looser than the app's own per-IP limits and only stop floods.
  waf_rate_rules = {
    api-all = { priority = 40, limit = var.waf_rate_limits.api, path = "/api/", match = "STARTS_WITH", method = null }
    auth    = { priority = 10, limit = var.waf_rate_limits.auth, path = "/api/v1/auth/", match = "STARTS_WITH", method = null }
    resume  = { priority = 11, limit = var.waf_rate_limits.resume, path = "/portal/me/resume", match = "ENDS_WITH", method = "PUT" }
    ai-reach = {
      priority = 12, limit = var.waf_rate_limits.ai_reach, path = "/bd/ai-reach/search", match = "ENDS_WITH", method = null
    }
    # The one path ending /respond is an assessment turn.
    turns = { priority = 13, limit = var.waf_rate_limits.turns, path = "/respond", match = "ENDS_WITH", method = null }
  }

  waf_size_rules = {
    # A form carrying one upload id.
    resume-body = { priority = 20, bytes = 8192, path = "/portal/me/resume" }
    # services/voice_relay.MAX_CHUNK_BYTES.
    voice-audio-body = { priority = 21, bytes = 16000, path = "/audio" }
  }

  waf_managed_rules = {
    AWSManagedRulesCommonRuleSet          = 50
    AWSManagedRulesAmazonIpReputationList = 51
  }
}

resource "aws_wafv2_web_acl" "edge" {
  # checkov:skip=CKV_AWS_192: no Java in the stack, so the Log4j rule group protects nothing here
  # checkov:skip=CKV2_AWS_31: WAF logging bills per request; sampled requests and rule metrics answer what a rule matched
  count    = var.enable_waf ? 1 : 0
  provider = aws.us_east_1
  name     = "${var.name_prefix}-edge"
  scope    = "CLOUDFRONT"

  default_action {
    allow {}
  }

  dynamic "rule" {
    for_each = local.waf_rate_rules
    content {
      name     = rule.key
      priority = rule.value.priority

      action {
        block {
          custom_response {
            response_code = 429
          }
        }
      }

      statement {
        rate_based_statement {
          limit              = rule.value.limit
          aggregate_key_type = "IP"

          scope_down_statement {
            # WAF refuses an and_statement with one part, hence the two shapes.
            dynamic "byte_match_statement" {
              for_each = rule.value.method == null ? [1] : []
              content {
                search_string         = rule.value.path
                positional_constraint = rule.value.match
                field_to_match {
                  uri_path {}
                }
                text_transformation {
                  priority = 0
                  type     = "LOWERCASE"
                }
              }
            }

            dynamic "and_statement" {
              for_each = rule.value.method == null ? [] : [1]
              content {
                statement {
                  byte_match_statement {
                    search_string         = rule.value.path
                    positional_constraint = rule.value.match
                    field_to_match {
                      uri_path {}
                    }
                    text_transformation {
                      priority = 0
                      type     = "LOWERCASE"
                    }
                  }
                }
                statement {
                  byte_match_statement {
                    search_string         = rule.value.method
                    positional_constraint = "EXACTLY"
                    field_to_match {
                      method {}
                    }
                    text_transformation {
                      priority = 0
                      type     = "NONE"
                    }
                  }
                }
              }
            }
          }
        }
      }

      visibility_config {
        cloudwatch_metrics_enabled = true
        metric_name                = "${var.name_prefix}-waf-${rule.key}"
        sampled_requests_enabled   = true
      }
    }
  }

  dynamic "rule" {
    for_each = local.waf_size_rules
    content {
      name     = rule.key
      priority = rule.value.priority

      action {
        block {
          custom_response {
            response_code = 413
          }
        }
      }

      statement {
        and_statement {
          statement {
            byte_match_statement {
              search_string         = rule.value.path
              positional_constraint = "ENDS_WITH"
              field_to_match {
                uri_path {}
              }
              text_transformation {
                priority = 0
                type     = "LOWERCASE"
              }
            }
          }
          statement {
            size_constraint_statement {
              comparison_operator = "GT"
              size                = rule.value.bytes
              field_to_match {
                body {
                  # A body longer than WAF inspects (16 KB) is over both limits.
                  oversize_handling = "MATCH"
                }
              }
              text_transformation {
                priority = 0
                type     = "NONE"
              }
            }
          }
        }
      }

      visibility_config {
        cloudwatch_metrics_enabled = true
        metric_name                = "${var.name_prefix}-waf-${rule.key}"
        sampled_requests_enabled   = true
      }
    }
  }

  dynamic "rule" {
    for_each = local.waf_managed_rules
    content {
      name     = rule.key
      priority = rule.value

      override_action {
        count {}
      }

      statement {
        managed_rule_group_statement {
          vendor_name = "AWS"
          name        = rule.key
        }
      }

      visibility_config {
        cloudwatch_metrics_enabled = true
        metric_name                = "${var.name_prefix}-waf-${rule.key}"
        sampled_requests_enabled   = true
      }
    }
  }

  visibility_config {
    cloudwatch_metrics_enabled = true
    metric_name                = "${var.name_prefix}-waf"
    sampled_requests_enabled   = true
  }
}
