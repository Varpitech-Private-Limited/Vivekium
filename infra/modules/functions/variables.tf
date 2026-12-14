variable "name_prefix" {
  description = "Prefix for every name, e.g. vivekium or vivekium-rehearsal."
  type        = string
}

variable "permissions_boundary_arn" {
  description = "The workload permissions boundary from infra/bootstrap."
  type        = string
}

variable "images" {
  description = "The image of each function (api, web, worker, worker-long, migrate): uri is repository@sha256:digest, digest is that digest alone, exposed to the code as IMAGE_DIGEST."
  type = map(object({
    uri    = string
    digest = string
  }))

  validation {
    condition     = toset(keys(var.images)) == toset(["api", "migrate", "web", "worker", "worker-long"])
    error_message = "images must name exactly api, migrate, web, worker and worker-long."
  }

  validation {
    condition     = alltrue([for image in values(var.images) : endswith(image.uri, "@${image.digest}")])
    error_message = "Each image uri must end with @ and its own digest: functions run images by digest, never by tag."
  }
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

variable "media_task" {
  description = "The media_task module's outputs: where worker-long starts the video task, and the two roles it passes."
  type = object({
    cluster_arn         = string
    task_definition_arn = string
    container_name      = string
    security_group_id   = string
    role_arns           = list(string)
  })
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

variable "mail_resource_arns" {
  description = "The SES identity and configuration set the worker may send through (module.mail); nothing else."
  type        = list(string)
}

variable "mail_from_addresses" {
  description = "The platform sender addresses (contact@, noreply@); the only From the sandbox recipient grant allows."
  type        = list(string)
}

variable "log_retention_days" {
  type    = number
  default = 30
}

variable "parameter_path" {
  description = "Parameter Store path whose SecureString parameters the api and worker load at cold start (values typed by the owner; never in Terraform)."
  type        = string
  validation {
    condition     = can(regex("^/[a-z0-9-]+/[a-z0-9-]+/$", var.parameter_path))
    error_message = "parameter_path is /<prefix>/<environment>/ with a trailing slash."
  }
}
