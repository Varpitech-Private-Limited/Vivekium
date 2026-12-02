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
}

variable "subnet_ids" {
  description = "Private subnets a run task is started in (passed through by the caller of RunTask)."
  type        = list(string)
}

variable "vpc_id" {
  type = string
}
