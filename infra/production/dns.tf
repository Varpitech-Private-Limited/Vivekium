resource "aws_route53_zone" "this" {
  # checkov:skip=CKV2_AWS_38: DNSSEC needs a DS record entered at the registrar (Squarespace) and a wrong one takes the domain, and its mail, offline. Decided, pending: revisit after launch.
  # checkov:skip=CKV2_AWS_39: query logging needs a CloudWatch log group in us-east-1 and bills for every query. Decided, pending: add if abuse appears.
  name    = var.domain
  comment = "Vivekium public zone. Delegated from Squarespace by changing nameservers."

  # Holds the domain's mail; losing it takes Google Workspace offline.
  lifecycle {
    prevent_destroy = true
  }
}

# Google Workspace mail. These mirror the records that exist at Squarespace DNS
# (read from public DNS 2026-12-02) and MUST be present here before the
# nameservers move, or mail stops. Any further mail record found at Squarespace
# (SPF, DKIM under another selector, DMARC) is added here before the switch.
resource "aws_route53_record" "mx" {
  zone_id = aws_route53_zone.this.zone_id
  name    = var.domain
  type    = "MX"
  ttl     = 14400
  records = [
    "1 aspmx.l.google.com.",
    "5 alt1.aspmx.l.google.com.",
    "5 alt2.aspmx.l.google.com.",
    "10 alt3.aspmx.l.google.com.",
    "10 alt4.aspmx.l.google.com.",
  ]

  lifecycle {
    prevent_destroy = true
  }
}

# Interim web records, copied from Squarespace DNS (read 2026-12-02) so the
# domain serves what it serves today after delegation. They are replaced by
# CloudFront aliases when the edge is built.
resource "aws_route53_record" "apex_web" {
  # checkov:skip=CKV2_AWS_23: interim address records copied from Squarespace so the domain serves what it serves today. Replaced by a CloudFront alias when the edge is built.
  zone_id = aws_route53_zone.this.zone_id
  name    = var.domain
  type    = "A"
  ttl     = 14400
  records = ["198.49.23.144", "198.49.23.145", "198.185.159.144", "198.185.159.145"]
}

resource "aws_route53_record" "www_web" {
  zone_id = aws_route53_zone.this.zone_id
  name    = "www.${var.domain}"
  type    = "CNAME"
  ttl     = 14400
  records = ["ext-sq.squarespace.com"]
}

# Google's CNAME proof that the domain is ours (Squarespace panel, 2026-12-05).
resource "aws_route53_record" "google_verification" {
  zone_id = aws_route53_zone.this.zone_id
  name    = "23v3mhqw52er.${var.domain}"
  type    = "CNAME"
  ttl     = 300
  records = ["gv-e36zvhuoxfype4.dv.googlehosted.com"]
}

resource "aws_route53_record" "apex_txt" {
  zone_id = aws_route53_zone.this.zone_id
  name    = var.domain
  type    = "TXT"
  ttl     = 1800
  records = ["google-site-verification=C4kfklB6wX73nIHFHFD_MUtTdiwNy-oCtfsuXGwPZvY"]
}
