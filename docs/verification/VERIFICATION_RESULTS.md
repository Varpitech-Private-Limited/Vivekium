# Verification results

Produced by `backend/scripts/verify_live.py` against the live vendor
endpoints. Everything below is an OBSERVED result; nothing here is inferred
from documentation.

- Run at: 2026-12-08 23:45:46Z
- Commit: `bafc5b0e13be6379746ea487cb444c6bf062da5f`
- Reasoning path: `gpt-6.1-terra`
- Extraction path: `gpt-6-luna`
- Embedding path: `voyage-4`

Every path exercised returned the shape this codebase was built against.

| Path | Vendor | Model | Result | ms | Detail |
|---|---|---|---:|---:|---|
| `reasoning` | OpenAI | `gpt-6.1-terra` | PASS | 7547 | 692 characters of text returned |
| `extraction` | OpenAI | `gpt-6-luna` | PASS | 8797 | top-level object with keys ['comments', 'education', 'experience', 'role_fit', 'skills'] |
| `embedding` | Voyage | `voyage-4` | PASS | 1672 | 2 vectors, 1024 wide |
| `credential_failure` | OpenAI | `gpt-6-luna` | PASS | 828 | 401 classified as credential, breaker trips on first |
| `timeout` | OpenAI | `gpt-6.1-terra` | PASS | 1937 | raised inside the budget: openai exhausted for task_type=report_synthesis: timeout (ConnectTimeout); timeout (ConnectTimeout); timeout (ConnectTimeout) |
| `rate_limit` | OpenAI | `gpt-6-luna` | NOT PROVOKED | 6344 | the call succeeded, so no rate limit was reached. The classifier and the retry-after reader remain proven only against recorded fixtures. |

## What a NOT PROVOKED row means

The branch could not be reached without abusing the vendor. It is not a pass
and it is not a failure: it means the behaviour remains proven only against the
hand-authored fixtures in `backend/tests/fixtures/vendor/`.

## Next

Remove the corresponding rows from `VERIFICATION_PENDING.md` **only** for the
paths that show PASS above. A row is removed by a run that succeeded, never by
a run that was attempted.
