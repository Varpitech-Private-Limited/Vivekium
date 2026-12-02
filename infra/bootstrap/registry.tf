# The one image registry. It lives in bootstrap because a release copies the
# image in before it applies the plan that points functions at it; a registry
# created by that same plan would not exist yet when the copy runs.
# Images are promoted by digest, so tags never move.
resource "aws_ecr_repository" "app" {
  # checkov:skip=CKV_AWS_136: AES256 at rest; a customer-managed KMS key bills monthly while idle and adds nothing for public-source images
  name                 = "vivekium-app"
  image_tag_mutability = "IMMUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "AES256"
  }
}

resource "aws_ecr_lifecycle_policy" "app" {
  repository = aws_ecr_repository.app.name

  # Keep enough history to roll back a few releases; untagged layers go after a week.
  policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "Expire untagged images after 7 days"
        selection    = { tagStatus = "untagged", countType = "sinceImagePushed", countUnit = "days", countNumber = 7 }
        action       = { type = "expire" }
      },
      {
        rulePriority = 2
        description  = "Keep the 30 most recent release images"
        selection    = { tagStatus = "tagged", tagPrefixList = ["sha-"], countType = "imageCountMoreThan", countNumber = 30 }
        action       = { type = "expire" }
      },
    ]
  })
}

output "app_repository_url" {
  description = "Release images are copied here by digest."
  value       = aws_ecr_repository.app.repository_url
}
