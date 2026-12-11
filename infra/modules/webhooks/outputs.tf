output "function" {
  description = "Name, ARN, the version this apply published, and the live alias, in the functions module's shape."
  value = {
    name           = aws_lambda_function.this.function_name
    arn            = aws_lambda_function.this.arn
    version        = aws_lambda_function.this.version
    live_alias_arn = aws_lambda_alias.live.arn
  }
}

output "function_url_domain" {
  value = trimsuffix(trimprefix(aws_lambda_function_url.this.function_url, "https://"), "/")
}
