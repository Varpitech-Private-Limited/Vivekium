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

# The queue the upload-arrived rule sends to (task 3.7). Its policy is written
# here, so no other module may attach a policy to the same queue.
variable "upload_events_queue" {
  type = object({
    arn = string
    url = string
  })
}
