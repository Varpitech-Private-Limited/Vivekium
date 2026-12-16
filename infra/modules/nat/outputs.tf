output "group_name" {
  value = aws_autoscaling_group.this.name
}

output "public_ip" {
  value = aws_eip.this.public_ip
}

output "security_group_id" {
  value = aws_security_group.this.id
}
