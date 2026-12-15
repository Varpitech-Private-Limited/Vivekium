resource "aws_sns_topic" "alerts" {
  # checkov:skip=CKV_AWS_26: CloudWatch alarms cannot publish to a topic under the AWS-managed SNS key, and customer-managed keys are excluded by the idle cost rule
  name = "${var.name_prefix}-alerts"
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

locals {
  # Aurora Serverless v2 at 4 ACU allows several hundred; the functions should never approach this.
  db_connections_high = 100

  function_alarms = merge([
    for key, name in var.function_names : {
      "${key}-errors"    = { function = name, metric = "Errors" }
      "${key}-throttles" = { function = name, metric = "Throttles" }
    }
  ]...)
}

resource "aws_cloudwatch_metric_alarm" "function" {
  for_each            = local.function_alarms
  alarm_name          = "${var.name_prefix}-${each.key}"
  namespace           = "AWS/Lambda"
  metric_name         = each.value.metric
  dimensions          = { FunctionName = each.value.function }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "api_duration" {
  alarm_name          = "${var.name_prefix}-api-p95-near-timeout"
  namespace           = "AWS/Lambda"
  metric_name         = "Duration"
  dimensions          = { FunctionName = var.api_function_name }
  extended_statistic  = "p95"
  period              = 300
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = var.api_timeout_seconds * 1000 * 0.8
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "dlq" {
  for_each            = var.queues
  alarm_name          = "${var.name_prefix}-${each.key}-dead-letters"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  dimensions          = { QueueName = each.value.dlq_name }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "queue_age" {
  for_each            = var.queues
  alarm_name          = "${var.name_prefix}-${each.key}-oldest-message"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateAgeOfOldestMessage"
  dimensions          = { QueueName = each.value.name }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 900
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "db_at_max" {
  alarm_name          = "${var.name_prefix}-database-at-max-capacity"
  namespace           = "AWS/RDS"
  metric_name         = "ServerlessDatabaseCapacity"
  dimensions          = { DBClusterIdentifier = var.db_cluster_id }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 3
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = var.db_max_capacity
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "db_connections" {
  alarm_name          = "${var.name_prefix}-database-connections-high"
  namespace           = "AWS/RDS"
  metric_name         = "DatabaseConnections"
  dimensions          = { DBClusterIdentifier = var.db_cluster_id }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 2
  comparison_operator = "GreaterThanThreshold"
  threshold           = local.db_connections_high
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

# Breaks the cost goal: the database stayed awake a full three hours while the api served nothing.
resource "aws_cloudwatch_metric_alarm" "db_awake_no_traffic" {
  alarm_name          = "${var.name_prefix}-database-awake-with-no-traffic"
  alarm_description   = "Aurora capacity above 0 for 3 hours while the api had no invocations"
  evaluation_periods  = 3
  datapoints_to_alarm = 3
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = 1
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  metric_query {
    id          = "awake_idle"
    expression  = "IF(FILL(capacity, 0) > 0 AND FILL(invocations, 0) == 0, 1, 0)"
    return_data = true
  }

  metric_query {
    id = "capacity"
    metric {
      namespace   = "AWS/RDS"
      metric_name = "ServerlessDatabaseCapacity"
      dimensions  = { DBClusterIdentifier = var.db_cluster_id }
      stat        = "Minimum"
      period      = 3600
    }
  }

  metric_query {
    id = "invocations"
    metric {
      namespace   = "AWS/Lambda"
      metric_name = "Invocations"
      dimensions  = { FunctionName = var.api_function_name }
      stat        = "Sum"
      period      = 3600
    }
  }
}

# Bedrock publishes per ModelId; the query sums every model.
resource "aws_cloudwatch_metric_alarm" "bedrock_throttles" {
  alarm_name          = "${var.name_prefix}-bedrock-throttles"
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]

  metric_query {
    id          = "throttles"
    expression  = "SELECT SUM(InvocationThrottles) FROM SCHEMA(\"AWS/Bedrock\", ModelId)"
    period      = 300
    return_data = true
  }
}

resource "aws_cloudwatch_metric_alarm" "ses" {
  for_each = {
    bounce-rate    = { metric = "Reputation.BounceRate", threshold = 0.05 }
    complaint-rate = { metric = "Reputation.ComplaintRate", threshold = 0.001 }
  }
  alarm_name          = "${var.name_prefix}-ses-${each.key}"
  namespace           = "AWS/SES"
  metric_name         = each.value.metric
  statistic           = "Maximum"
  period              = 3600
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = each.value.threshold
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_ce_anomaly_monitor" "services" {
  name              = "${var.name_prefix}-services"
  monitor_type      = "DIMENSIONAL"
  monitor_dimension = "SERVICE"
}

resource "aws_ce_anomaly_subscription" "email" {
  name             = "${var.name_prefix}-cost-anomalies"
  frequency        = "DAILY"
  monitor_arn_list = [aws_ce_anomaly_monitor.services.arn]

  subscriber {
    type    = "EMAIL"
    address = var.alert_email
  }

  threshold_expression {
    dimension {
      key           = "ANOMALY_TOTAL_IMPACT_ABSOLUTE"
      match_options = ["GREATER_THAN_OR_EQUAL"]
      values        = ["10"]
    }
  }
}

# A broken API answers 500 as a normal response, so `Errors` (crashed
# invocations) stays at zero. Url5xxCount counts the 5xx a function URL returned;
# the dimension is the `live` alias the distribution reads. Few users: three in
# five minutes is already a pattern.
resource "aws_cloudwatch_metric_alarm" "url_5xx" {
  for_each            = toset(["api", "web"])
  alarm_name          = "${var.name_prefix}-${each.key}-http-5xx"
  alarm_description   = "The ${each.key} function answered HTTP 500 or worse at least 3 times in 5 minutes. Runbook: docs/operations/ALARM_RUNBOOK.md#http-5xx"
  namespace           = "AWS/Lambda"
  metric_name         = "Url5xxCount"
  dimensions          = { FunctionName = var.function_names[each.key], Resource = "${var.function_names[each.key]}:live" }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = 3
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}
