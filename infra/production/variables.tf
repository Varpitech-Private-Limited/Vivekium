variable "region" {
  description = "Home region for everything except the CloudFront certificate (register I-30). Supply it in terraform.tfvars (gitignored)."
  type        = string
}

variable "certificate_region" {
  description = "The one region CloudFront reads certificates from. Supply it in terraform.tfvars (gitignored)."
  type        = string
}

variable "domain" {
  description = "Apex domain served by this deployment."
  type        = string
  default     = "vivekium.com"
}

variable "alert_email" {
  description = "Receives budget alerts. Supply it in terraform.tfvars (gitignored)."
  type        = string
}

variable "monthly_budget_usd" {
  description = "Monthly cost budget. Starts small; adjust after the first bill (DEVOPS_DELIVERY section 8)."
  type        = number
  default     = 25
}

variable "transcribe_monthly_budget_usd" {
  description = "Monthly Amazon Transcribe budget (the candidate voice stream). Small on purpose; raise it from the first real month."
  type        = number
  default     = 10
}

variable "python_image_digest" {
  description = "Digest (sha256:...) of the release's Python image (backend/): api and the workers. Set by the pipeline; images are promoted by digest, never by tag."
  type        = string

  validation {
    condition     = can(regex("^sha256:[0-9a-f]{64}$", var.python_image_digest))
    error_message = "python_image_digest must be sha256: followed by 64 hex characters."
  }
}

variable "node_image_digest" {
  description = "Digest (sha256:...) of the release's Node image (frontend/): the web function. Set by the pipeline."
  type        = string

  validation {
    condition     = can(regex("^sha256:[0-9a-f]{64}$", var.node_image_digest))
    error_message = "node_image_digest must be sha256: followed by 64 hex characters."
  }
}

variable "ecr_repository" {
  description = "Image registry created in infra/bootstrap."
  type        = string
  default     = "vivekium-app"
}

variable "firebase_auth_host" {
  description = "Firebase's auth handler host; CloudFront serves it under /__/auth on our own host (Q-59)."
  type        = string
  default     = "pick-ready.firebaseapp.com"
}

variable "attach_domain_names" {
  description = "Attach the public hosts and the staff host to the distribution. The public names moved from the suspended account's distribution with update-domain-association on 2026-12-10 (CNAMEAlreadyExists before that)."
  type        = bool
  default     = true
}

variable "enable_waf" {
  description = "AWS WAF on the distribution (register W-34 says no WAF; docs/operations/ALARM_RUNBOOK.md#waf)."
  type        = bool
  default     = false
}

variable "otel_exporter_otlp_endpoint" {
  description = "OTLP/HTTP collector for GenAI spans and metrics; empty leaves export off. A collector that needs a header secret takes it from the functions' SSM parameters, not from here."
  type        = string
  default     = ""
}
