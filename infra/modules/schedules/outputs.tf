output "schedule_group_name" {
  value = aws_scheduler_schedule_group.this.name
}

# What the functions that call schedule_once need (backend/app/core/config.py).
output "function_environment" {
  value = {
    SCHEDULE_GROUP_NAME = aws_scheduler_schedule_group.this.name
    SCHEDULER_ROLE_ARN  = aws_iam_role.scheduler.arn
    SCHEDULE_TARGET_ARN = var.target_queue_arn
  }
}
