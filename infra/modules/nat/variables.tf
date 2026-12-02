variable "name_prefix" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "public_subnet_id" {
  type = string
}

variable "private_route_table_ids" {
  type = list(string)
}

variable "alarm_topic_arn" {
  type = string
}

variable "instance_type" {
  type    = string
  default = "t4g.nano"
}
