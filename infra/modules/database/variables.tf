variable "name_prefix" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}

variable "client_security_group_ids" {
  type = list(string)
}

# Newest Aurora PostgreSQL in Mumbai on 2026-12-02 whose Serverless v2 minimum capacity is 0.
variable "engine_version" {
  type    = string
  default = "17.11"
}

variable "min_capacity" {
  type    = number
  default = 0
}

variable "max_capacity" {
  type    = number
  default = 4
}

variable "seconds_until_auto_pause" {
  type    = number
  default = 3600
}

variable "deletion_protection" {
  type    = bool
  default = true
}

variable "database_name" {
  type    = string
  default = "vivekium"
}
