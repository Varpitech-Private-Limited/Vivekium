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
