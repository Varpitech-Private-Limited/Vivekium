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
  # use_lockfile gives S3-native locking, so there is no lock table to pay for.
  backend "s3" {}
}

provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project   = "vivekium"
      ManagedBy = "terraform"
    }
  }
}

# CloudFront reads its certificate from us-east-1 only.
provider "aws" {
  alias  = "us_east_1"
  region = var.certificate_region

  default_tags {
    tags = {
      Project   = "vivekium"
      ManagedBy = "terraform"
    }
  }
}
