# Releases of 2026-12-14 and 2026-12-15 (PRs #107 to #112)

Each PR passed its required CI checks, was merged, and was released by its own `release.yml` run. The production gate was approved by the agent under the owner's written instruction of 2026-12-14.

| PR | Change | Merge | Release run | Result |
|---|---|---|---|---|
| #110 | Demo mode opens only with a developer-set secret (V-50) | `69934da8` | 49261624413 | success |
| #109 | Recording plays from memory with a loading state (V-30, V-31, V-49) | `84b522ba` | 49261639431 | success |
| #108 | Stronger GitHub and ZIP parsers; agents get parsed facts only (S-32) | `4db809d4` | 49266762947 | success |
| #107 | Yukti five-part score (S-21) | `1c723822` | 49270738985 | success |
| #111 | Worker may email any recipient; a refused send is visible | `4ec1fd52` | 49279687219 | success |
| #112 | V-HINT: KPI or KRA attachment, proof note, acceptance tests | `b3bea2f9` | 49523477552 | success |

After the last release, 2026-12-15:

- `GET https://app.vivekium.com/api/health`: 200, `image_digest` `sha256:fdd77342f3a26cd62c02c18ce7a0b80f95a6b38127a26c5a0934299fdaf19293`.
- `https://vivekium.com`, `https://app.vivekium.com` and `https://demo.vivekium.com`: 200.
- The release log names migration `0148_vhint_kpi_file`.
- Email: see [EMAIL_DELIVERY_2026-12-14.md](EMAIL_DELIVERY_2026-12-14.md).

## Not verified

- No signed-in person has used these features on production.
- Candidates scored before PR #107 keep their six-part result (OPEN T-05).
- Demo sign-in is off, as decided: `GET https://demo.vivekium.com/api/v1/auth/demo-status` answers `{"demo_mode":false}`, because production sets neither secret. The demo page itself still loads.
