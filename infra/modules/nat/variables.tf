variable "name_prefix" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "public_subnet_ids" {
  description = "The group may start the instance in any of these; a second zone covers a zone outage or a capacity shortage."
  type        = list(string)
}

variable "private_route_table_ids" {
  type = list(string)
}

variable "alarm_topic_arn" {
  type = string
}

variable "permissions_boundary_arn" {
  description = "Every role the release creates carries the workload boundary."
  type        = string
}

variable "instance_type" {
  type    = string
  default = "t4g.nano"
}

variable "ami_id" {
  description = "Pins the image. Null follows the latest Amazon Linux, which rolls a new NAT whenever AWS publishes a newer one."
  type        = string
  default     = null
}
