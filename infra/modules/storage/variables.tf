variable "name_prefix" {
  type = string
}

variable "app_origin" {
  type    = string
  default = "https://app.vivekium.com"
}

variable "force_destroy" {
  type    = bool
  default = false
}
