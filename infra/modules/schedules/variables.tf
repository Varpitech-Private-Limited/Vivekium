variable "name_prefix" {
  description = "Prefix for every name, e.g. vivekium or vivekium-rehearsal."
  type        = string
}

variable "permissions_boundary_arn" {
  description = "The workload permissions boundary from infra/bootstrap."
  type        = string
}

variable "target_queue_arn" {
  description = "Queue every schedule sends to (data-duties)."
  type        = string
}

variable "client_role_names" {
  description = "Roles of the functions that create one-time schedules (api, worker)."
  type        = set(string)
  default     = []
}

variable "enabled" {
  type    = bool
  default = false
}
