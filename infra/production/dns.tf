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

# The web records are CloudFront aliases, made by module.edge. The interim
# Squarespace copies leave the state without being deleted: the apex A record is
# now the alias with the same name and type.
removed {
  from = aws_route53_record.apex_web
  lifecycle {
    destroy = false
  }
}

removed {
  from = aws_route53_record.www_web
  lifecycle {
    destroy = false
  }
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
  records = [
    "google-site-verification=C4kfklB6wX73nIHFHFD_MUtTdiwNy-oCtfsuXGwPZvY",
    # Platform and company mail is sent by Google Workspace (register I-60).
    "v=spf1 include:_spf.google.com ~all",
  ]
}

# Google Workspace DKIM public key (Admin console, Authenticate email,
# 2026-12-15). One TXT string holds 255 characters, so the value is split.
resource "aws_route53_record" "google_dkim" {
  zone_id = aws_route53_zone.this.zone_id
  name    = "google._domainkey.${var.domain}"
  type    = "TXT"
  ttl     = 1800
  records = ["v=DKIM1; k=rsa; p=MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAyuXfwdZnoFMC5t9mKcf616M3luqBMqfKczEkxIiQxFtJErjcdUhXdnu2BwWfB7gfRENfyfcg2CozJErZVvDJExCRJOrYUqVBh4X2IklK8koSwHg0rWqGTMDZu5SRNyN6PpqzaAuJhilbSUxoWX/N/26ZQ9YUYvAiSN9GHJyvkbONPdZhEfZQfQy1rAS4rQUa4\"\"uBSuRAEvP/ZGBexsduWEHroxlc/RQ/4SLahkD2+2zw25zmFpxk3B6Rv/TueUoBM8a4rfd/fdr2Vl9eE2dcPipvK032fvhNo7eCKQ4bTBLR02llrDWBm5nd+WUd671IsjVtxgDzaLB2gi9K8x7p36QIDAQAB"]
}
