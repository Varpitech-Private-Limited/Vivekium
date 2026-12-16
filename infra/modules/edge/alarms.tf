# CloudFront publishes its metrics only in us-east-1, and an alarm can act only
# on a topic in its own region, so the edge has its own topic to the same alert
# address (INF-03). The function URLs' own 5xx alarms (observability) do not see
# a 5xx that CloudFront makes itself: an origin timeout or an unreachable origin.
resource "aws_sns_topic" "edge_alerts" {
  # checkov:skip=CKV_AWS_26: CloudWatch alarms cannot publish to a topic under the AWS-managed SNS key, and customer-managed keys are excluded by the idle cost rule
  provider = aws.us_east_1
  name     = "${var.name_prefix}-edge-alerts"
}

resource "aws_sns_topic_subscription" "edge_email" {
  provider  = aws.us_east_1
  topic_arn = aws_sns_topic.edge_alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

resource "aws_cloudwatch_metric_alarm" "edge_5xx" {
  provider            = aws.us_east_1
  alarm_name          = "${var.name_prefix}-edge-5xx"
  alarm_description   = "More than 5 percent of requests at CloudFront answered 5xx in 3 of 5 minutes. Runbook: docs/operations/ALARM_RUNBOOK.md#edge-5xx"
  namespace           = "AWS/CloudFront"
  metric_name         = "5xxErrorRate"
  dimensions          = { DistributionId = aws_cloudfront_distribution.this.id, Region = "Global" }
  statistic           = "Average"
  period              = 60
  evaluation_periods  = 5
  datapoints_to_alarm = 3
  comparison_operator = "GreaterThanThreshold"
  threshold           = 5
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.edge_alerts.arn]
}
