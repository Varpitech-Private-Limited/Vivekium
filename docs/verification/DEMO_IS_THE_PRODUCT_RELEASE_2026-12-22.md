# Release: the demo is the product (2026-12-22, W-85, W-86)

**Status:** measurement. Pull request #187, merge `35262017`, Release workflow run 51034947692: success.

Checked on the live hosts after the release, in Chrome, with no change made to production data:

| Check | Result |
|---|---|
| `https://demo.vivekium.com/` | 200, the hub with the sample people |
| `https://app.vivekium.com/api/health` | 200 |
| 29 product pages on the demo host: 18 company, 5 candidate, 3 Business Development, 3 Provider | Each rendered, with no error state, no unanswered API call and no request to another origin |
| The Leadership analysis (`app-farhan-head-eng`) | About 11,500 words on the page, sub-parameters and Join and Stay present |
| "Download report" on `app-meena-data` | `v-hint-analysis-Meena-Example.pdf`, 153,893 bytes, a PDF |

Not checked: the full proctored assessment on the live host, which needs a camera, and phone widths.
