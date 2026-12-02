output "plan_role_arn" {
  description = "Set as the repository variable AWS_PLAN_ROLE_ARN. An ARN is not a secret."
  value       = aws_iam_role.plan.arn
}

output "release_role_arn" {
  description = "Set as the repository variable AWS_RELEASE_ROLE_ARN."
  value       = aws_iam_role.release.arn
}

output "workload_boundary_arn" {
  description = "Every role the release role creates must name this as its permissions boundary."
  value       = aws_iam_policy.workload_boundary.arn
}

output "oidc_provider_arn" {
  value = aws_iam_openid_connect_provider.github.arn
}
