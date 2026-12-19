# Name servers move to Route 53, 2026-12-10 (measurement)

Owner statement of 2026-12-10: the `vivekium.com` name servers move to the AWS zone and mail must not stop (register I-56). Read from public DNS and the AWS CLI before the owner changed the name servers at Squarespace.

## Name servers of zone `Z01104791FPA3XH7BDD2T` (account `646145579297`)

`ns-1370.awsdns-43.org`, `ns-1736.awsdns-25.co.uk`, `ns-802.awsdns-36.net`, `ns-119.awsdns-14.com`

## Checked in the zone before the switch

| Record | Result |
|---|---|
| Five Google MX | answer on all four AWS name servers, same values as Squarespace |
| Apex TXT `google-site-verification` and the Google verification CNAME | same values as Squarespace |
| Four certificate validation CNAMEs | present |
| Amazon SES DKIM (three CNAMEs) and `mail.` MX and SPF | present |
| `vivekium.com`, `www`, `app`, `demo` (A and AAAA aliases to `d1xlnyc0p5i2q5.cloudfront.net`) | HTTPS 200 with a valid certificate, placeholder page |
| DNSSEC at the registrar | off (`delegationSigned: false`) |

Squarespace answered no apex SPF, no `_dmarc` and no `google._domainkey` record, so none was copied. Only common names can be probed, so an unusual record at Squarespace would not show here.

## Names moved between distributions

The suspended account's distribution held the four names (`CNAMEAlreadyExists`). With four TXT proof records at Squarespace, `aws cloudfront update-domain-association` moved all four to distribution `E25ORPO5F6LPS5`.
