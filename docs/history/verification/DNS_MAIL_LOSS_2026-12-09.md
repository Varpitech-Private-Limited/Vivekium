# Why moving the name servers cost mail, 2026-12-09 (measurement)

Read from public DNS, the registrar's RDAP record, the AWS CLI and Squarespace's help pages on 2026-12-09 (IST).

## Cause

- On 2026-12-02 `vivekium.com` was delegated to a Route 53 zone in account `589885114704` ([DNS_DELEGATION_2026-12-02.md](DNS_DELEGATION_2026-12-02.md)). That account is suspended (register I-52).
- Today its name servers (`ns-1449.awsdns-53.org`, `ns-1950.awsdns-51.co.uk`, `ns-416.awsdns-52.com`) answer `Query refused` for `vivekium.com`, so no MX record can be read through them.
- Inference: this is the mail loss the owner reported. The moment the zone stopped answering was not observed.

## State today

| Item | State |
|---|---|
| Name servers | Squarespace (`nse1` to `nse4.squarespacedns.com`); registrar record last changed 2026-12-05 |
| Mail | five Google MX, site verification TXT and verification CNAME answer correctly |
| DNSSEC | off (`delegationSigned: false`); no CAA record |
| New zone `Z01104791FPA3XH7BDD2T` (account `646145579297`) | holds the same mail records; not delegated |
| Certificate | ACM `us-east-1` for the apex, `www`, `app`, `demo`, created by a targeted apply (`1 added, 0 changed, 0 destroyed`); `ISSUED`, all four names `SUCCESS`, after the CNAMEs were added at Squarespace |
| CloudFront | no distribution in the new account; an edge answers the four names like an unknown host |

## Squarespace DNS

Squarespace's help page [DNS records for web hosting](https://support.squarespace.com/hc/en-us/articles/31119879125645-DNS-records-for-web-hosting) offers an `ALIAS` record at `@` (DNSSEC off). It does not say whether `ALIAS` can sit beside MX and TXT: not tried. The pages read mention no API for editing records.

## Decided (register I-53)

Name servers stay at Squarespace. The owner added the four certificate validation CNAMEs on 2026-12-09; all four answer on the four Squarespace name servers or on public resolvers, and the five MX and the verification TXT are unchanged. `ALIAS @` and CNAMEs for `www`, `app`, `demo` follow once the distribution exists.

## Risks for the release

- The suspended account's distribution may still hold the four alternate domain names (not verifiable from outside). If so, creating the new distribution fails with `CNAMEAlreadyExists`.
- `infra/production/dns.tf` on `main` lacks the verification CNAME that the applied state holds; the fix is uncommitted on branch `infra/fresh-deploy-dns`.
