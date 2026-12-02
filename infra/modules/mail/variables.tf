variable "name_prefix" {
  description = "Prefix for every name, e.g. vivekium or vivekium-rehearsal."
  type        = string
}

variable "domain" {
  description = "Sending domain. Its apex SPF, MX and DMARC records are not managed here."
  type        = string
  default     = "vivekium.com"
}

variable "zone_id" {
  type = string
}

variable "mail_from_subdomain" {
  type    = string
  default = "mail"
}
