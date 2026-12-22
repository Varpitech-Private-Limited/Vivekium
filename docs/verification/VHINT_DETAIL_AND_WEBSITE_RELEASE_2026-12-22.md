# Release: the detailed V-HINT Analysis and the website (2026-12-22, W-87, W-88)

**Status:** measurement. Released on the owner's instruction of 2026-12-22 ("No need of my approval. Deploy everything to live").

| Change | Pull request | Merge | Release workflow run |
|---|---|---|---|
| Detailed V-HINT Analysis (W-87) | #188 | `7e2cfa78` | 51068126364: success |
| Website specification, Privacy and Terms of 22 December 2026 (W-88) | #189 | `2eb9e975` | 51071345762: success |

Checked on the live hosts after the second release, in Chrome, with no change made to production data:

| Check | Result |
|---|---|
| `https://app.vivekium.com/api/health` | 200 |
| 12 public pages on `vivekium.com` at 1440, 820 and 375 pixels | Each rendered, one main heading each, no sideways page scroll, no script error |
| 21 internal links on those pages | None broken |
| Book Demo button | One style everywhere |
| Header menu | Opens; Escape closes it |
| `/privacy` and `/terms` | "Effective date: 22 December 2026" |
| 29 product pages on `demo.vivekium.com` | Each rendered, with no error state, no unanswered API call and no request to another origin |
| "Download report" in the demo | A PDF, 153,893 bytes |

Not checked: a live V-HINT Analysis written by the real AI model at the new length. Its length, time and cost are unmeasured. The lawyer's review of the Privacy and Terms text is open (O-L1).
