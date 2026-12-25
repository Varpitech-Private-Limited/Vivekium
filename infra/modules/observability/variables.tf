variable "name_prefix" {
  description = "Prefix for every name, e.g. vivekium or vivekium-rehearsal."
  type        = string
}

variable "alert_email" {
  description = "Receives alarms and cost anomalies; the subscription is confirmed by clicking the mail."
  type        = string
}

variable "function_names" {
  description = "Function names to alarm on, keyed by function (api, web, worker, ...)."
  type        = map(string)
}

variable "queues" {
  description = "The queues module output."
  type = map(object({
    name     = string
    url      = string
    arn      = string
    dlq_name = string
    dlq_arn  = string
  }))
}

variable "db_cluster_id" {
  type = string
}

variable "api_function_name" {
  type = string
}

variable "db_max_capacity" {
  description = "Must equal the database module's max_capacity."
  type        = number
  default     = 4
}

variable "api_timeout_seconds" {
  description = "Must equal the api function timeout in the functions module."
  type        = number
  default     = 120
}

variable "scoring_log_group_name" {
  description = "Log group of the worker that runs assessment scoring (the scoring queue's consumer)."
  type        = string
}

variable "ai_calls_per_hour" {
  description = "Alarm when more model calls than this are made in one hour."
  type        = number
  default     = 1000
}

variable "ai_injection_flags_per_hour" {
  description = "Alarm when more candidate texts than this are flagged as instructions in one hour."
  type        = number
  default     = 10
}

variable "ai_refusal_rate_percent" {
  description = "Alarm when refusals are more than this percent of model calls in an hour."
  type        = number
  default     = 5
}

variable "ai_refusal_min_calls" {
  description = "The refusal rate is judged only when at least this many calls were made in the hour."
  type        = number
  default     = 20
}

variable "ai_truncated_per_hour" {
  description = "Alarm when more truncated model answers than this occur in one hour."
  type        = number
  default     = 5
}

variable "ai_schema_violations_per_hour" {
  description = "Alarm when more schema violations than this occur in one hour."
  type        = number
  default     = 5
}

variable "ai_unavailable_per_hour" {
  description = "Alarm when more unanswered model calls than this occur in one hour."
  type        = number
  default     = 5
}
