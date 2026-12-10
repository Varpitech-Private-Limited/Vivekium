output "name_servers" {
  description = "Enter these at Squarespace (custom nameservers) once mail records are verified."
  value       = aws_route53_zone.this.name_servers
}

output "zone_id" {
  value = aws_route53_zone.this.zone_id
}

output "functions" {
  description = "Per function: name, ARN, the version this apply published, and the live alias. The release moves live to these versions."
  value       = merge(module.functions.functions, { webhooks = module.webhooks.function })
}

output "distribution_id" {
  value = module.edge.distribution_id
}

output "distribution_domain_name" {
  value = module.edge.distribution_domain_name
}

output "python_image_digest" {
  value = var.python_image_digest
}

output "node_image_digest" {
  value = var.node_image_digest
}

output "alarm_topic_arn" {
  value = module.observability.alarm_topic_arn
}
