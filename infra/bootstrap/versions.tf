terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }

  # Bucket, key and region come from backend.hcl (gitignored):
  #   terraform init -backend-config=backend.hcl
  # The state key is bootstrap/terraform.tfstate. The release role is denied
  # every write to that prefix, so a pipeline run cannot rewrite its own trust.
  backend "s3" {}
}

provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project   = "vivekium"
      ManagedBy = "terraform"
      Stack     = "bootstrap"
    }
  }
}
