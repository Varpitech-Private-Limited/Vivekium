locals {
  hosts = concat(var.domain_names, var.unlisted_domain_names)
}

# The certificate the distribution serves: the apex and one label under it, so
# a new host needs no new certificate and appears in no certificate log. The
# apex's validation record below proves the wildcard too (ACM gives a name and
# its wildcard one record per account), so it creates no record of its own.
resource "aws_acm_certificate" "wildcard" {
  provider                  = aws.us_east_1
  domain_name               = var.domain_names[0]
  subject_alternative_names = ["*.${var.domain_names[0]}"]
  validation_method         = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_acm_certificate_validation" "wildcard" {
  provider        = aws.us_east_1
  certificate_arn = aws_acm_certificate.wildcard.arn
  depends_on      = [aws_route53_record.validation]
}

# No longer served. It keeps the validation records below in place: a change
# to its names replaces it and those records, which the release refuses
# (scripts/release/guard_plan.py). Retire it in its own release.
resource "aws_acm_certificate" "this" {
  provider                  = aws.us_east_1
  domain_name               = var.domain_names[0]
  subject_alternative_names = slice(var.domain_names, 1, length(var.domain_names))
  validation_method         = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

# A name and its wildcard share one validation record, hence allow_overwrite.
# The apex record also renews the wildcard certificate: never delete it.
resource "aws_route53_record" "validation" {
  for_each = {
    for dvo in aws_acm_certificate.this.domain_validation_options : dvo.domain_name => dvo
  }
  zone_id         = var.zone_id
  name            = each.value.resource_record_name
  type            = each.value.resource_record_type
  records         = [each.value.resource_record_value]
  ttl             = 300
  allow_overwrite = true
}

resource "aws_acm_certificate_validation" "this" {
  provider                = aws.us_east_1
  certificate_arn         = aws_acm_certificate.this.arn
  validation_record_fqdns = [for record in aws_route53_record.validation : record.fqdn]
}

resource "aws_route53_record" "alias" {
  for_each = var.create_alias_records ? {
    for pair in setproduct(local.hosts, ["A", "AAAA"]) : "${pair[0]}-${pair[1]}" => { name = pair[0], type = pair[1] }
  } : {}
  zone_id = var.zone_id
  name    = each.value.name
  type    = each.value.type
  # The records were first written by hand on 2026-12-10, before the delegation.
  allow_overwrite = true

  alias {
    name                   = aws_cloudfront_distribution.this.domain_name
    zone_id                = aws_cloudfront_distribution.this.hosted_zone_id
    evaluate_target_health = false
  }
}
