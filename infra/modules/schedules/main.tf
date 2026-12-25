# Timed work (CLOUD_WORKLOADS group 4). Two shapes, both sending the dispatch
# payload to the data-duties queue:
#   nightly   one rule per sweep in backend/app/workers/schedule.py SCHEDULE,
#             all in one window. tests/test_schedule_parity.py compares them.
#   one-time  created by the code when work becomes due (schedule_once), in
#             this group, deleted by the scheduler after it fires.
# No rule runs more often than nightly: a 5 or 15 minute sweep keeps the
# database awake for ever. One exception, owner decision W-38 (2026-12-16):
# the outbox check runs hourly from 08:00 to 21:00 India time, so the database
# still pauses at night. The drift check (Humalligence O4) runs weekly, less
# often than nightly, because each case is a model call.

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}
data "aws_region" "current" {}

locals {
  # Mirrors SCHEDULE in backend/app/workers/schedule.py, entry for entry.
  nightly = toset([
    "pickready.sweep_background_jobs",
    "pickready.refresh_dashboard_views",
    "pickready.reconcile_job_setup",
    "pickready.reconcile_queued_emails",
    "pickready.reconcile_mailboxes",
    "pickready.remind_unsaved_skills",
    "pickready.reconcile_proctoring_sessions",
    "pickready.reconcile_interviews",
    "pickready.release_held_assessments",
    "pickready.reconcile_assessment_credits",
    "pickready.reconcile_project_intake",
    "pickready.purge_assessment_media",
    "pickready.purge_closed_job_assessments",
    "pickready.erase_archived_tenant_objects",
    "pickready.reconcile_candidate_erasures",
    "pickready.reconcile_context_index",
    "pickready.repair_semantic_index",
    "pickready.purge_proctoring_events",
    "pickready.sweep_consent_lifecycle",
    "pickready.sweep_bgv_reminders",
    "pickready.sweep_bgv_runs",
    "pickready.report_ai_health",
    "pickready.check_ai_drift",
    "pickready.expire_credit_lots",
  ])

  # Mirrors the entries of SCHEDULE whose expression is WORKING_HOURS_EXPRESSION.
  working_hours = toset(["pickready.sweep_background_jobs"])

  # Mirrors the entries of SCHEDULE whose expression is WEEKLY_EXPRESSION.
  weekly = toset(["pickready.check_ai_drift"])

  schedules_arn = "arn:${data.aws_partition.current.partition}:scheduler:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:schedule/${aws_scheduler_schedule_group.this.name}/*"
}

resource "aws_scheduler_schedule_group" "this" {
  name = var.name_prefix
}

data "aws_iam_policy_document" "trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.current.account_id]
    }
  }
}

resource "aws_iam_role" "scheduler" {
  name                 = substr("vivekium-wl-${var.name_prefix}-scheduler", 0, 64)
  assume_role_policy   = data.aws_iam_policy_document.trust.json
  permissions_boundary = var.permissions_boundary_arn
}

data "aws_iam_policy_document" "send" {
  statement {
    sid       = "SendToTargetQueue"
    actions   = ["sqs:SendMessage"]
    resources = [var.target_queue_arn]
  }
}

resource "aws_iam_role_policy" "send" {
  name   = "send-to-queue"
  role   = aws_iam_role.scheduler.id
  policy = data.aws_iam_policy_document.send.json
}

resource "aws_scheduler_schedule" "nightly" {
  for_each = local.nightly

  # pickready.sweep_background_jobs is sweep-background-jobs, as ScheduledTask.rule derives it.
  name                         = replace(trimprefix(each.key, "pickready."), "_", "-")
  group_name                   = aws_scheduler_schedule_group.this.name
  schedule_expression          = contains(local.working_hours, each.key) ? "cron(0 8-21 * * ? *)" : contains(local.weekly, each.key) ? "cron(0 3 ? * SUN *)" : "cron(0 2 * * ? *)"
  schedule_expression_timezone = "Asia/Kolkata"
  state                        = var.enabled ? "ENABLED" : "DISABLED"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = var.target_queue_arn
    role_arn = aws_iam_role.scheduler.arn
    # The dispatch payload (`dispatch.payload_for`) with an empty run_id:
    # nothing polls a sweep.
    input = jsonencode({ run_id = "", task = each.key, args = [], kwargs = {} })
  }
}

# The functions that create one-time schedules may create them only in this
# group, and pass only the scheduler role.
data "aws_iam_policy_document" "create_once" {
  statement {
    sid       = "CreateOneTimeSchedules"
    actions   = ["scheduler:CreateSchedule"]
    resources = [local.schedules_arn]
  }

  statement {
    sid       = "PassSchedulerRole"
    actions   = ["iam:PassRole"]
    resources = [aws_iam_role.scheduler.arn]
    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role_policy" "create_once" {
  for_each = var.client_role_names

  name   = "create-one-time-schedules"
  role   = each.value
  policy = data.aws_iam_policy_document.create_once.json
}
