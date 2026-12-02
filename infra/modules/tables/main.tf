resource "aws_dynamodb_table" "this" {
  # checkov:skip=CKV_AWS_119: no customer-managed KMS keys (idle cost); encrypted with the AWS-owned key (default). The AWS-managed key would make every table update call kms:Decrypt as the caller, which the release role is denied
  name                        = "${var.name_prefix}-state"
  billing_mode                = "PAY_PER_REQUEST"
  hash_key                    = "pk"
  range_key                   = "sk"
  deletion_protection_enabled = var.deletion_protection

  attribute {
    name = "pk"
    type = "S"
  }

  attribute {
    name = "sk"
    type = "S"
  }

  # Expiry is eventual (can lag by days); readers must also check expires_at.
  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }

  point_in_time_recovery {
    enabled = true
  }
}
