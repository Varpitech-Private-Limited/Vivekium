# AI spend and injection, watched through log lines (INF-04, AI-10). The model
# vendor sends AWS no metric, and a metric filter cannot read the number out of
# `cost_usd=0.01` in a text line, so spend is watched as a count of model calls
# plus the application's own spend-cap line. Runbook:
# docs/operations/ALARM_RUNBOOK.md#ai-spend-and-injection
#
# `ai.call ` and `ai.spend_cap_exceeded_live` are the router's lines; a filter
# whose line is not logged counts nothing and its alarm stays OK.
locals {
  # The functions that call a model or screen candidate text.
  ai_functions = { for k, n in var.function_names : k => n if contains(["api", "worker", "worker-long"], k) }

  ai_patterns = {
    calls       = { metric = "AiCalls", pattern = "\"ai.call \"" }
    spend-cap   = { metric = "AiSpendCapExceeded", pattern = "\"ai.spend_cap_exceeded_live\"" }
    injection   = { metric = "AiInjectionFlags", pattern = "\"interview.violation\" \"label=injection\"" }
    quarantined = { metric = "AiInjectionFlags", pattern = "\"safety.chunk_quarantined\"" }
  }

  ai_filters = {
    for pair in setproduct(keys(local.ai_functions), keys(local.ai_patterns)) :
    "${pair[0]}-${pair[1]}" => { function = pair[0], kind = pair[1] }
  }

  ai_count_alarms = {
    ai-calls-spike = {
      metric = "AiCalls", period = 3600, threshold = var.ai_calls_per_hour
      text   = "More model calls in an hour than expected: a flood or a retry loop is spending money."
    }
    ai-spend-cap-exceeded = {
      metric = "AiSpendCapExceeded", period = 300, threshold = 0
      text   = "The AI spend cap was exceeded on a live request."
    }
    ai-injection-spike = {
      metric = "AiInjectionFlags", period = 3600, threshold = var.ai_injection_flags_per_hour
      text   = "Candidate text flagged as instructions (interview answers and retrieved chunks) spiked."
    }
  }
}

resource "aws_cloudwatch_log_metric_filter" "ai" {
  for_each       = local.ai_filters
  name           = "${var.name_prefix}-ai-${each.key}"
  log_group_name = "/aws/lambda/${local.ai_functions[each.value.function]}"
  pattern        = local.ai_patterns[each.value.kind].pattern

  metric_transformation {
    name          = local.ai_patterns[each.value.kind].metric
    namespace     = "Vivekium/${var.name_prefix}"
    value         = "1"
    default_value = "0"
  }
}

resource "aws_cloudwatch_metric_alarm" "ai_count" {
  for_each            = local.ai_count_alarms
  alarm_name          = "${var.name_prefix}-${each.key}"
  alarm_description   = "${each.value.text} Runbook: docs/operations/ALARM_RUNBOOK.md#ai-spend-and-injection"
  namespace           = "Vivekium/${var.name_prefix}"
  metric_name         = each.value.metric
  statistic           = "Sum"
  period              = each.value.period
  evaluation_periods  = 1
  threshold           = each.value.threshold
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  depends_on          = [aws_cloudwatch_log_metric_filter.ai]
}
