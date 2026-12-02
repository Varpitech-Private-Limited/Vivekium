# DNS delegation to Route 53, 2026-12-02

**Status:** measurement (a dated record, not a specification). Read from public DNS and the AWS CLI on 2026-12-02 by the engineer. Account ids and credentials are omitted. Code: `infra/production/`.

## 1. What was applied

| Item | State |
|---|---|
| Terraform state | private, versioned, encrypted S3 bucket in `ap-south-1`; S3-native lock file (`use_lockfile`), no lock table |
| Hosted zone | `vivekium.com`, public, in Route 53 |
| Mail records | five Google MX and the Google site-verification TXT, copied from Squarespace DNS before delegation |
| Interim web records | apex `A` (four Squarespace addresses) and `www` CNAME `ext-sq.squarespace.com`, so the domain serves what it served before; replaced by CloudFront aliases when the edge is built |
| Certificate | ACM, `us-east-1`, `vivekium.com` and `www.vivekium.com`, DNS validation; status `ISSUED` |
| Budget | monthly cost budget with alerts at 80 percent actual and 100 percent forecast |

No application resource exists yet.

## 2. Checks after the owner set the Squarespace nameservers

| Check | Result |
|---|---|
| NS on 1.1.1.1 and 9.9.9.9 | the four Route 53 nameservers |
| NS, MX and TXT on 8.8.8.8 | intermittent `SERVFAIL`; retries alternate between success and failure. No DS record exists at `.com`, so DNSSEC is not the cause. Treated as resolver cache lag (hypothesis), not re-checked after this record |
| Each of the four Route 53 nameservers asked directly | identical MX, TXT, A and CNAME answers |
| Apex A and `www` CNAME | as in section 1 |
| MX | all five Google records, on five public resolvers |
| TXT | the Google site-verification record |
| ACM | both names `SUCCESS`; validation CNAMEs visible on public DNS |

**Not verified:** a real test mail to an `@vivekium.com` mailbox, and the 8.8.8.8 behaviour after cache expiry. No SPF, DKIM or DMARC record is published (none existed at Squarespace under the names checked); adding them is a separate owner decision.
