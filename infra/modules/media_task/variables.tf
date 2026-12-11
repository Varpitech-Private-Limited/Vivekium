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

variable "environment" {
  description = "The workers' own variables (functions module): database, table, queues, bucket, parameter path."
  type        = map(string)
}

variable "data_policy_json" {
  description = "The workers' data access policy: parameters, database sign-in, table, objects, queue sends."
  type        = string
}

variable "subnet_ids" {
  description = "Private subnets a run task is started in (passed through by the caller of RunTask)."
  type        = list(string)
}

variable "vpc_id" {
  type = string
}
