output "functions" {
  value = {
    for key, fn in aws_lambda_function.this : key => {
      name           = fn.function_name
      arn            = fn.arn
      version        = fn.version
      live_alias_arn = aws_lambda_alias.live[key].arn
    }
  }
}

output "api_function_url_domain" {
  value = local.url_domain["api"]
}

output "web_function_url_domain" {
  value = local.url_domain["web"]
}

output "voice_relay_function_url_domain" {
  value = local.url_domain["voice-relay"]
}

output "security_group_id" {
  value = aws_security_group.functions.id
}

output "queue_consumers" {
  description = "Queue key to the function key of the worker that consumes it."
  value       = local.consumer
}

# For the media task, which runs the backend image outside Lambda.
output "environment" {
  value = local.env
}

output "data_policy_json" {
  value = data.aws_iam_policy_document.data.json
}
