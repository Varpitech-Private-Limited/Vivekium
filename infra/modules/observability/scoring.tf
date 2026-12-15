# Scoring writes two tokens a person must read the same day
# (backend/app/services/siddhi/report.py, functional_assessment.run_assessment):
# a V-HINT statement withheld for review, and a report written with skills Not
# assessed after the final attempt. One of either pages.
locals {
  scoring_tokens = {
    prism_statement_withheld = {
      token       = "prism.statement_withheld_for_review"
      metric      = "PrismStatementWithheld"
      description = "A V-HINT Analysis statement could not be traced to the candidate's evidence and was withheld; the report was written flagged for human review."
    }
    miti_not_assessed_final = {
      token       = "miti.not_assessed_final_report"
      metric      = "MitiNotAssessedFinalReport"
      description = "A V-HINT Analysis was written with one or more skills Not assessed after the final scoring attempt; it is flagged for human review."
    }
  }
}

resource "aws_cloudwatch_log_metric_filter" "scoring" {
  for_each       = local.scoring_tokens
  name           = "${var.name_prefix}-${replace(each.key, "_", "-")}"
  log_group_name = var.scoring_log_group_name
  pattern        = "\"${each.value.token}\""

  metric_transformation {
    name          = each.value.metric
    namespace     = "Vivekium/${var.name_prefix}"
    value         = "1"
    default_value = "0"
  }
}

resource "aws_cloudwatch_metric_alarm" "scoring" {
  for_each            = local.scoring_tokens
  alarm_name          = "${var.name_prefix}-${replace(each.key, "_", "-")}"
  alarm_description   = each.value.description
  namespace           = "Vivekium/${var.name_prefix}"
  metric_name         = aws_cloudwatch_log_metric_filter.scoring[each.key].metric_transformation[0].name
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}
