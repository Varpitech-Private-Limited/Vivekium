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

variable "bucket_arns" {
  description = "Buckets the task reads recordings from and writes results to."
  type        = map(string)

  # The site's own assets are published only by the release; a function that
  # could write them could serve script to every visitor.
  validation {
    condition     = !contains(keys(var.bucket_arns), "web_assets")
    error_message = "bucket_arns must not include web_assets."
  }
}

variable "subnet_ids" {
  description = "Private subnets a run task is started in (passed through by the caller of RunTask)."
  type        = list(string)
}

variable "vpc_id" {
  type = string
}
