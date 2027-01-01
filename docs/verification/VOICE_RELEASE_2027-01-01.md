# Browser voice: both releases, 2027-01-01 and 2027-01-02

**Status:** current. Evidence for register row W-147. The owner approved both releases on 2027-01-01, without the wait between them.

| Check | Release 1, PR 244 (merge `e95e0749`) | Release 2, PR 245 (merge `9f167950`) |
|---|---|---|
| CI | 39 checks passed, 4 skipped, on `0992926b` | 41 passed, 5 skipped, on `4eb34c78`, after one repeat of a backend part whose one second speed limit a slow runner missed by 0.06 s |
| Release run | 53174234923, apply and promote succeeded | 53187193694, apply and promote succeeded |
| Terraform | Nothing deleted | `Apply complete! Resources: 0 added, 9 changed, 18 destroyed.` All 18 are the relay function with its alias, URL, role, policy, permissions, log group, alarms and filters, the two other voice filters and alarms, and the Transcribe budget |
| Migration | `0183_candidate_mobile`, no new one | The same |
| Served digest | `sha256:835fe5b4...`, confirmed by the smoke test | `sha256:7833e36b...`, confirmed by the smoke test |
| AI check on the live models | Five samples of five passed | Passed |
| Public, sign-in, invitation and demo pages | 200 at 1440 and 390 px, no sideways scroll, no script error | The same |
| Other | Privacy and Terms dated 1 January 2027; `Permissions-Policy` allows the microphone on the product host | `/api/voice-relay/` answers 404 |

The snapshot pruning step warned "Permission denied" in both releases, as in earlier ones.

## Not checked live

Nobody has spoken into a real microphone: [VOICE_MIC_TEST_SHEET.md](VOICE_MIC_TEST_SHEET.md) is not done. Safari on a Mac was not opened. The steps only the owner can do (`infra/bootstrap`, the speech key, the Sarvam account) are in [../operations/VOICE_RELEASE_2_REMOVAL.md](../operations/VOICE_RELEASE_2_REMOVAL.md).
