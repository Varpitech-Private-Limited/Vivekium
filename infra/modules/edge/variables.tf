variable "name_prefix" {
  description = "Prefix for every name, e.g. vivekium or vivekium-rehearsal."
  type        = string
}

variable "domain_names" {
  description = "Hosts the distribution answers; the first is the certificate's primary name."
  type        = list(string)
}

variable "unlisted_domain_names" {
  description = "Hosts one label under the first domain name that the distribution also answers. The wildcard certificate covers them, so no public certificate log names them."
  type        = list(string)
  default     = []
}

variable "zone_id" {
  description = "Route 53 hosted zone for certificate validation and alias records."
  type        = string
}

variable "attach_domain_names" {
  description = "Put domain_names on the distribution as alternate domain names. Off while another distribution still holds them (CNAMEAlreadyExists); the certificate stays attached so AssociateAlias can move them."
  type        = bool
  default     = true
}

variable "create_alias_records" {
  description = "Point domain_names at the distribution."
  type        = bool
  default     = false
}

variable "api_function_url_domain" {
  type = string
}

variable "web_function_url_domain" {
  type = string
}

variable "api_function_name" {
  type = string
}

variable "web_function_name" {
  type = string
}

variable "webhooks_function_url_domain" {
  description = "The webhook receiver's function URL host (task 3.10)."
  type        = string
}

variable "webhooks_function_name" {
  type = string
}

variable "voice_relay_function_url_domain" {
  description = "The Sarvam relay's streaming function URL host (AI_INTERVIEW_DESIGN 7.1)."
  type        = string
}

variable "voice_relay_function_name" {
  type = string
}

variable "web_assets_bucket" {
  type = object({
    name                 = string
    arn                  = string
    regional_domain_name = string
    id                   = string
  })
}

variable "web_assets_base_policy_json" {
  description = "The storage module's web_assets policy (TLS only); CloudFront read is added to it here."
  type        = string
}

variable "firebase_auth_host" {
  type    = string
  default = "pick-ready.firebaseapp.com"
}

variable "permissions_boundary_arn" {
  description = "The workload permissions boundary from infra/bootstrap."
  type        = string
}

variable "alert_email" {
  description = "Receives the edge alarms; the email subscription must be confirmed once."
  type        = string
}

variable "enable_waf" {
  description = "Put an AWS WAF web ACL on the distribution. Off: register W-34 (no WAF). Bills monthly; see waf.tf."
  type        = bool
  default     = false
}

variable "waf_rate_limits" {
  description = "Requests per client IP per 5 minutes before the WAF answers 429."
  type = object({
    api      = number
    auth     = number
    resume   = number
    ai_reach = number
    turns    = number
  })
  default = {
    api      = 3000
    auth     = 200
    resume   = 100
    ai_reach = 100
    turns    = 600
  }
}
