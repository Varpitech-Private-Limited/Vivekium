variable "name_prefix" {
  type = string
}

variable "queues" {
  type = map(object({
    visibility_timeout_seconds = number
  }))
  default = {
    "waiting-person" = { visibility_timeout_seconds = 300 }
    "scoring"        = { visibility_timeout_seconds = 1200 }
    "bulk"           = { visibility_timeout_seconds = 1200 }
    "mail"           = { visibility_timeout_seconds = 300 }
    # At least the timeout of the worker that consumes it (functions module), plus more than `STALE_HEARTBEAT` (workers/jobs.py): SQS offers a message again at the visibility timeout, and a worker killed at its own timeout must look dead by then or the ledger drops the redelivery as a duplicate (REL-D02).
    "data-duties" = { visibility_timeout_seconds = 1200 }
  }
}
