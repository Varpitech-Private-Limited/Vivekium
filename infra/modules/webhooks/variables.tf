variable "name_prefix" {
  description = "Prefix for every name, e.g. vivekium or vivekium-rehearsal."
  type        = string
}

variable "permissions_boundary_arn" {
  description = "The workload permissions boundary from infra/bootstrap."
  type        = string
}

variable "image" {
  description = "The Python image: uri is repository@sha256:digest, digest is that digest alone."
  type = object({
    uri    = string
    digest = string
  })

  validation {
    condition     = endswith(var.image.uri, "@${var.image.digest}")
    error_message = "The image uri must end with @ and its own digest: functions run images by digest, never by tag."
  }
}

variable "queue_key" {
  description = "The queue's key in infra/modules/queues, which the backend's dispatch looks up in QUEUE_URLS."
  type        = string
}

variable "queue" {
  description = "The one queue the receiver sends to (an entry of the queues module output)."
  type = object({
    url = string
    arn = string
  })
}

variable "parameter_path" {
  description = "Where the two webhook secrets live (RAZORPAY_WEBHOOK_SECRET, INBOUND_WEBHOOK_SECRET), with the trailing slash."
  type        = string

  validation {
    condition     = endswith(var.parameter_path, "/")
    error_message = "parameter_path ends with a slash, as the loader asks for it."
  }
}

variable "environment" {
  description = "Plain settings (no secrets), e.g. ENVIRONMENT=production."
  type        = map(string)
  default     = {}
}

variable "log_retention_days" {
  type    = number
  default = 30
}
