variable "name_prefix" {
  description = "Prefix for every name, e.g. vivekium or vivekium-rehearsal."
  type        = string
}

variable "permissions_boundary_arn" {
  description = "The workload permissions boundary from infra/bootstrap."
  type        = string
}

variable "image_uri" {
  description = "Backend image, repository@sha256:digest."
  type        = string
}

variable "image_digest" {
  description = "The sha256 digest of image_uri, exposed to the code as IMAGE_DIGEST."
  type        = string
}

variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  description = "Private subnets the functions run in."
  type        = list(string)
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

variable "queue_concurrency" {
  description = "Worker concurrency cap per queue. SQS event sources accept 2 at least, so lower values are raised to 2."
  type        = map(number)
  default = {
    waiting-person = 10
    scoring        = 5
    bulk           = 2
    mail           = 2
    data-duties    = 1
  }
}

variable "table_arn" {
  type = string
}

variable "bucket_arns" {
  description = "Buckets the api and worker read and write (uploads, media). Pass only those."
  type        = map(string)

  # The site's own assets are published only by the release; a function that
  # could write them could serve script to every visitor.
  validation {
    condition     = !contains(keys(var.bucket_arns), "web_assets")
    error_message = "bucket_arns must not include web_assets."
  }
}

variable "db_cluster_resource_id" {
  type = string
}

variable "db_secret_arn" {
  type = string
}

variable "db_endpoint" {
  type = string
}

variable "db_name" {
  type = string
}

variable "environment" {
  description = "Extra non-secret environment variables for all three functions."
  type        = map(string)
  default     = {}
}

variable "log_retention_days" {
  type    = number
  default = 30
}
