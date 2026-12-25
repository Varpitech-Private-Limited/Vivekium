# Hardening release, 2026-12-25

Status: measurement. Released. Five pull requests from the security, performance and token audits of 2026-12-25, each merged to `main` and shipped by its own release run.

## What shipped

| PR | Change | Release run | Result |
|---|---|---|---|
| 215 | Identity bound to one tenant; email read-only for users; no invite link in the demo backend; owner sign-in fails closed when `OWNER_EMAIL` is unset; trial mail cap 200 a day | 51734968122 | success |
| 213 | Web speed: lighter home and login bundles | 51737524594 | success |
| 214 | Infrastructure hardening (`fix(infra)`) | 51740174722 | success |
| 217 | Six indexes (`0170_perf_indexes`, built concurrently); lazy `voyageai`, LangGraph and reportlab imports; no model call inside a transaction (JD writer, team-review rewrite, interview `respond`); fair `release_held_assessments`; `contracts()` in 3 statements; transcript indexed once; `GET /jobs/public/{id}` limited to 30 a minute per IP | 51749488191 | success |
| 216 | Token cost: remarks and gap probes on their own task types; old interviewer modules (`hiring/evidence_graph.py`, `vaada_context.py`) and `hiring/scorecard.py` removed, with sweep tests | 51751416854 (attempt 2; attempt 1 failed when the image scan could not find the image it had just built) | success |

## Live measurements

Lighthouse 12, mobile, performance only, run against production after PR 214's release.

| Page | Before (2026-12-25 audit) | After |
|---|---|---|
| `https://vivekium.com/` | 79, LCP 5.2 s | 91, LCP 3.1 s, TBT 170 ms, 1244 KiB |
| `https://app.vivekium.com/login` | 61, TBT 870 ms, 2.2 MB | 92, LCP 3.1 s, TBT 140 ms, 486 KiB |

`GET https://app.vivekium.com/api/health` returned `{"status":"ok"}` with image digest `sha256:b94f4ac0...` after the last release (PR 216). The release run's live AI check passed.

## Local measurements, not production

- `python -X importtime -c "import app.main"`: about 11 s before, about 5.5 s after PR 217, on a busy development machine. Lambda cold start is not yet measured.
- `contracts()` for a job with two cycles: 5 statements before, 3 after.

## Not done

- The JD writer and team-review rewrite are not counted in the daily AI cap. The cap counts `background_jobs` rows, and these calls run during the request. Counting them needs an owner decision.
- Lambda memory is unchanged. Measure cold-start duration on the API function before resizing.
