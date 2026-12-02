variable "region" {
  description = "Home region (register I-30). IAM is global; this is where the provider talks."
  type        = string
  default     = "ap-south-1"
}

variable "allowed_regions" {
  description = "The only regions the release role may call. us-east-1 is here for the CloudFront certificate and WAF scope."
  type        = list(string)
  default     = ["ap-south-1", "us-east-1"]
}

variable "github_subject_prefix" {
  description = <<-EOT
    The immutable OIDC subject prefix of the repository, as GitHub reports it from
    `gh api repos/<owner>/<repo>/actions/oidc/customization/sub` (sub_claim_prefix).
    Looks like repo:OWNER@OWNER_ID/REPO@REPO_ID. A trust policy written with the
    plain repo:owner/name form never matches a token from this repository.
    Supply it in terraform.tfvars (gitignored).
  EOT
  type        = string

  validation {
    condition     = can(regex("^repo:[A-Za-z0-9_.-]+@[0-9]+/[A-Za-z0-9_.-]+@[0-9]+$", var.github_subject_prefix))
    error_message = "Expected repo:OWNER@OWNER_ID/REPO@REPO_ID (the immutable form)."
  }
}

variable "release_environment_names" {
  description = "Spellings of the GitHub environment whose approval gates a release. GitHub treats environment names case-insensitively; list the spelling the token carries. Tighten to one after the first observed token."
  type        = list(string)
  default     = ["production", "Production"]
}

variable "state_bucket" {
  description = "Terraform state bucket created by hand before Terraform existed. Supply it in terraform.tfvars."
  type        = string
}

variable "release_state_prefix" {
  description = "Key prefix the release and plan roles may use in the state bucket."
  type        = string
  default     = "production/"
}

variable "github_repository" {
  description = "OWNER/REPO by name, as it appears in a workflow reference. Supply it in terraform.tfvars (gitignored)."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", var.github_repository))
    error_message = "Expected OWNER/REPO."
  }
}
