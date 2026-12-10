variable "name_prefix" {
  type = string
}

variable "queues" {
  type = map(object({
    visibility_timeout_seconds = number
  }))
  default = {
    "waiting-person" = { visibility_timeout_seconds = 120 }
    "scoring"        = { visibility_timeout_seconds = 900 }
    "bulk"           = { visibility_timeout_seconds = 900 }
    "mail"           = { visibility_timeout_seconds = 120 }
    # At least the timeout of the worker that consumes it (functions module).
    "data-duties" = { visibility_timeout_seconds = 900 }
  }
}
