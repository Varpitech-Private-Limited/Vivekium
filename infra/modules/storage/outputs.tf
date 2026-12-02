output "buckets" {
  value = {
    for key, bucket in aws_s3_bucket.this : key => {
      name                 = bucket.bucket
      arn                  = bucket.arn
      regional_domain_name = bucket.bucket_regional_domain_name
    }
  }
}

output "web_assets_bucket_id" {
  value = aws_s3_bucket.this["web_assets"].id
}

# For the edge module: pass as source_policy_documents so the one web_assets policy stays TLS-only.
output "web_assets_tls_policy_json" {
  value = data.aws_iam_policy_document.tls_only["web_assets"].json
}
