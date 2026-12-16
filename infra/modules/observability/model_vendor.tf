# The model vendor (OpenAI, Voyage) is watched through the router's own log
# lines, not through a vendor metric (DOC-08). A revoked key, an exhausted
# balance or sustained 429s open the breaker or push the success rate below
# half; both lines are written by backend/app/services/llm_router.py. The
# webhook receiver never calls a model, so it is not filtered.
locals {
  model_vendor_tokens = {
    breaker_open = "llm_router.breaker_open"
    degraded     = "llm_router.degraded"
  }
  model_vendor_functions = { for k, n in var.function_names : k => n if k != "webhooks" }
  model_vendor_filters = {
    for pair in setproduct(keys(local.model_vendor_functions), keys(local.model_vendor_tokens)) :
    "${pair[0]}-${pair[1]}" => { function = pair[0], token = pair[1] }
  }
}

resource "aws_cloudwatch_log_metric_filter" "model_vendor" {
  for_each       = local.model_vendor_filters
  name           = "${var.name_prefix}-model-vendor-${replace(each.key, "_", "-")}"
  log_group_name = "/aws/lambda/${local.model_vendor_functions[each.value.function]}"
  pattern        = "\"${local.model_vendor_tokens[each.value.token]}\""

  metric_transformation {
    name          = "ModelVendorTrouble"
    namespace     = "Vivekium/${var.name_prefix}"
    value         = "1"
    default_value = "0"
  }
}

resource "aws_cloudwatch_metric_alarm" "model_vendor" {
  alarm_name          = "${var.name_prefix}-model-vendor-trouble"
  alarm_description   = "The model router opened its breaker or its success rate fell below half. Check the OpenAI and Voyage keys, balance and rate limits."
  namespace           = "Vivekium/${var.name_prefix}"
  metric_name         = "ModelVendorTrouble"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}
