variable "name_prefix" {
  description = "Prefix for every name, e.g. vivekium or vivekium-rehearsal."
  type        = string
}

variable "permissions_boundary_arn" {
  description = "The workload permissions boundary from infra/bootstrap."
  type        = string
}

variable "target_queue_arn" {
  description = "Queue the nightly message is sent to (data-duties)."
  type        = string
}

variable "enabled" {
  type    = bool
  default = false
}
