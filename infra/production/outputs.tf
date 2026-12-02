output "name_servers" {
  description = "Enter these at Squarespace (custom nameservers) once mail records are verified."
  value       = aws_route53_zone.this.name_servers
}

output "zone_id" {
  value = aws_route53_zone.this.zone_id
}
