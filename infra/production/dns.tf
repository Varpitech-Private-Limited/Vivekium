resource "aws_route53_zone" "this" {
  name    = var.domain
  comment = "Vivekium public zone. Delegated from Squarespace by changing nameservers."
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
}

# Interim web records, copied from Squarespace DNS (read 2026-12-02) so the
# domain serves what it serves today after delegation. They are replaced by
# CloudFront aliases when the edge is built.
resource "aws_route53_record" "apex_web" {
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

resource "aws_route53_record" "apex_txt" {
  zone_id = aws_route53_zone.this.zone_id
  name    = var.domain
  type    = "TXT"
  ttl     = 1800
  records = ["google-site-verification=C4kfklB6wX73nIHFHFD_MUtTdiwNy-oCtfsuXGwPZvY"]
}
