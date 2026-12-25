# The assessment's background work (docs/operations/ASSESSMENT_RUNBOOK.md).
# Its queues already have dead-letter and age alarms, and its workers an Errors
# alarm (alarms.tf). Neither sees a tracked task that raised: the worker answers
# SQS with a batch item failure, the ledger refuses the redelivery as a
# duplicate, and the invocation succeeds. `workers/runtime.py` logs every final
# failure as `taskrun.failed task=<name>`; these filters count it.
locals {
  # Task to the function that consumes its queue (functions module, queue_consumers).
  assessment_tasks = {
    paper-generation = { task = "pickready.generate_candidate_questions", function = "worker-long" }
    grading          = { task = "pickready.run_functional_assessment", function = "worker-long" }
    vhint-analysis   = { task = "pickready.generate_vhint_analysis", function = "worker-long" }
    papers-sweep     = { task = "pickready.reconcile_interviews", function = "worker-long" }
    project-reading  = { task = "pickready.process_candidate_project", function = "worker" }
    question-writing = { task = "pickready.write_interview_question", function = "worker" }
  }
}

resource "aws_cloudwatch_log_metric_filter" "assessment_task_failed" {
  for_each       = local.assessment_tasks
  name           = "${var.name_prefix}-assessment-failed-${each.key}"
  log_group_name = "/aws/lambda/${var.function_names[each.value.function]}"
  pattern        = "\"taskrun.failed\" \"task=${each.value.task}\""

  metric_transformation {
    name          = "AssessmentTaskFailed"
    namespace     = "Vivekium/${var.name_prefix}"
    value         = "1"
    default_value = "0"
  }
}

resource "aws_cloudwatch_metric_alarm" "assessment_task_failed" {
  alarm_name          = "${var.name_prefix}-assessment-task-failed"
  alarm_description   = "An interview preparation, live question, grading, V-HINT Analysis, interview sweep or project reading task failed after its retries. Runbook: docs/operations/ASSESSMENT_RUNBOOK.md#assessment-task-failed"
  namespace           = "Vivekium/${var.name_prefix}"
  metric_name         = "AssessmentTaskFailed"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  depends_on          = [aws_cloudwatch_log_metric_filter.assessment_task_failed]
}

# The interview sweep logs `interviews.swept` on every run that reached the end. It runs
# at each deadline and nightly at 02:00 India time, so 26 hours without one
# means the nightly schedule, the queue or the worker is not running it.
resource "aws_cloudwatch_log_metric_filter" "papers_swept" {
  name           = "${var.name_prefix}-papers-swept"
  log_group_name = "/aws/lambda/${var.function_names["worker-long"]}"
  pattern        = "\"interviews.swept\""

  metric_transformation {
    name          = "PapersSwept"
    namespace     = "Vivekium/${var.name_prefix}"
    value         = "1"
    default_value = "0"
  }
}

resource "aws_cloudwatch_metric_alarm" "papers_not_swept" {
  alarm_name          = "${var.name_prefix}-papers-not-swept"
  alarm_description   = "pickready.reconcile_interviews has not finished a run for 26 hours. Runbook: docs/operations/ASSESSMENT_RUNBOOK.md#papers-not-swept"
  namespace           = "Vivekium/${var.name_prefix}"
  metric_name         = aws_cloudwatch_log_metric_filter.papers_swept.metric_transformation[0].name
  statistic           = "Sum"
  period              = 3600
  evaluation_periods  = 26
  datapoints_to_alarm = 26
  threshold           = 1
  comparison_operator = "LessThanThreshold"
  # No log line at all is the failure this alarm exists for.
  treat_missing_data = "breaching"
  alarm_actions      = [aws_sns_topic.alerts.arn]
}

# `sweep_background_jobs` (hourly, 08:00 to 21:00 India time) logs this line only
# when a completed assessment has had no report for over 30 minutes. It reads the
# table, so it also catches grading that was never started or died quietly.
resource "aws_cloudwatch_log_metric_filter" "assessment_ungraded" {
  name           = "${var.name_prefix}-assessment-ungraded"
  log_group_name = "/aws/lambda/${var.function_names["worker-long"]}"
  pattern        = "\"assessment.ungraded_stale\""

  metric_transformation {
    name          = "AssessmentUngradedStale"
    namespace     = "Vivekium/${var.name_prefix}"
    value         = "1"
    default_value = "0"
  }
}

resource "aws_cloudwatch_metric_alarm" "assessment_ungraded" {
  alarm_name          = "${var.name_prefix}-assessment-ungraded"
  alarm_description   = "A completed assessment has had no report for over 30 minutes. Runbook: docs/operations/ASSESSMENT_RUNBOOK.md#assessment-ungraded"
  namespace           = "Vivekium/${var.name_prefix}"
  metric_name         = aws_cloudwatch_log_metric_filter.assessment_ungraded.metric_transformation[0].name
  statistic           = "Sum"
  period              = 3600
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

# The AI check (.github/workflows/ai-check.yml) invokes worker-long directly; a
# part whose checks fail raises, so `runtime.run_task` logs it as failed.
resource "aws_cloudwatch_log_metric_filter" "ai_check_failed" {
  name           = "${var.name_prefix}-ai-check-failed"
  log_group_name = "/aws/lambda/${var.function_names["worker-long"]}"
  pattern        = "\"taskrun.failed\" \"task=pickready.ai_release_check\""

  metric_transformation {
    name          = "AiCheckFailed"
    namespace     = "Vivekium/${var.name_prefix}"
    value         = "1"
    default_value = "0"
  }
}

resource "aws_cloudwatch_metric_alarm" "ai_check_failed" {
  alarm_name          = "${var.name_prefix}-ai-check-failed"
  alarm_description   = "A part of the post-release AI check failed: a live model wrote a paper, review, project summary or narrative that broke a check. Runbook: docs/operations/ASSESSMENT_RUNBOOK.md#ai-check-failed"
  namespace           = "Vivekium/${var.name_prefix}"
  metric_name         = aws_cloudwatch_log_metric_filter.ai_check_failed.metric_transformation[0].name
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

# The api logs `voice_stream_limit_hit` when a candidate's browser reports that
# Amazon Transcribe refused a stream (the concurrent streaming quota, or another
# refusal). Any one pages: candidates are typing instead of speaking.
resource "aws_cloudwatch_log_metric_filter" "voice_stream_limit_hit" {
  name           = "${var.name_prefix}-voice-stream-limit-hit"
  log_group_name = "/aws/lambda/${var.function_names["api"]}"
  pattern        = "\"voice_stream_limit_hit\""

  metric_transformation {
    name          = "VoiceStreamLimitHit"
    namespace     = "Vivekium/${var.name_prefix}"
    value         = "1"
    default_value = "0"
  }
}

# `voice_provider_fallback` (AI_INTERVIEW_DESIGN 7.2): a mic session left Sarvam
# for Amazon Transcribe. The relay logs the failures it sees, the api the ones
# only the browser saw; both feed one metric. Any one alarms: Sarvam is primary.
resource "aws_cloudwatch_log_metric_filter" "voice_provider_fallback" {
  for_each       = toset(["api", "voice-relay"])
  name           = "${var.name_prefix}-voice-provider-fallback-${each.key}"
  log_group_name = "/aws/lambda/${var.function_names[each.key]}"
  pattern        = "\"voice_provider_fallback\""

  metric_transformation {
    name          = "VoiceProviderFallback"
    namespace     = "Vivekium/${var.name_prefix}"
    value         = "1"
    default_value = "0"
  }
}

resource "aws_cloudwatch_metric_alarm" "voice_provider_fallback" {
  alarm_name          = "${var.name_prefix}-voice-provider-fallback"
  alarm_description   = "A mic session fell back from Sarvam AI to Amazon Transcribe. Runbook: docs/operations/ASSESSMENT_RUNBOOK.md#voice-provider-fallback"
  namespace           = "Vivekium/${var.name_prefix}"
  metric_name         = "VoiceProviderFallback"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  depends_on          = [aws_cloudwatch_log_metric_filter.voice_provider_fallback]
}

resource "aws_cloudwatch_metric_alarm" "voice_stream_limit_hit" {
  alarm_name          = "${var.name_prefix}-voice-stream-limit-hit"
  alarm_description   = "Amazon Transcribe refused a candidate's voice stream. Runbook: docs/operations/ASSESSMENT_RUNBOOK.md#voice-stream-limit-hit"
  namespace           = "Vivekium/${var.name_prefix}"
  metric_name         = aws_cloudwatch_log_metric_filter.voice_stream_limit_hit.metric_transformation[0].name
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}
