# Legal pages: the published text and its open points

**Status:** the owner's text of 2026-12-21 is published since 2026-12-22 ([record](../verification/OWNER_SPECS_RELEASE_2026-12-22.md)). No lawyer's review of it is recorded (OPEN O-L1). The additions in section 5 are released with W-88 on the owner's instruction of 2026-12-22; the lawyer has not reviewed them either.
**Rule:** later owner statements win. This text replaces the draft set of 5 November 2026 and the rulings listed in section 3.

## 1. Where the text lives

- One source, `frontend/lib/legal/documents.ts`: the Privacy Policy (15 sections, with the Cancellation and Refund Policy as section 14) and the Terms & Conditions (23 sections). The owner's text of 21 December 2026 is kept word for word, checked by `website-copy.test.tsx`; section 5 lists what the 2026-12-22 text adds.
- `/privacy` and `/terms` render it, and so does the card the portals open (`components/legal/`). `legal.test.tsx` checks that both read the same, that sections are numbered in order and that each page's contents list links to them.
- The assessment consent sentence names "Terms of Service" and "Privacy Policy". Those names open the card; the Terms page itself is headed "Terms & Conditions".

## 2. Versions

A candidate agrees once per assessment, and the row stores `privacy_policy_version` and `terms_version` (`backend/app/core/config.py`). A change to the text moves the version, so each new assessment records the text it was shown. Current: privacy `2026-12-22`, terms `2026-12-22`. `consent_version` names the sentence and the statements shown beside it (`2026-12-21.2`; `2026-12-23.1` once W-96 is released); `report_download_digest` is the digest of the download statement itself. Rows already written keep the version they were given.

## 3. What the new text changes, for the owner and the lawyer

| Subject | Earlier | Now |
|---|---|---|
| Employer's download of a candidate's reports | The Terms said the employer may view and download them for that job only, that the candidate can withdraw consent, and that reports and recording are removed when the job closes | Not stated in the Terms. The consent screen states the download rule beside the one tick, in the wording approved on 2026-12-16 (W-51), so the recorded consent rests on what the candidate was shown. Withdrawal stays on the candidate's page |
| Recording | Terms: camera, microphone, transcription with only the text kept, blocked paste | Terms: stated in section 6 since 2026-12-22 (section 5 below). The consent screen states the recording, who can view it and the transcription; the rules screen after it states the recording and the paste rule |
| Refunds | V-24: pro-rata for unused reports, no 7-day clause | Request within 7 days of payment, with deductions; paid within 10 working days |
| Cancellation | At any time, ending at the paid period | May not be available after activation, provisioning or delivery |
| Plan terms | Rollover, Trial and renewal written in the Terms | The Terms point to the Plans & Pricing page |
| Marketing email | "We do not send marketing email" | Promotional communications where permitted, with consent where required, and an opt-out |
| Grievances | Acknowledged in 7 days, answered in 30 | Acknowledged in 48 hours, addressed in the period the law sets. Grievance Officer named: Manjunath Madugula |
| Liability | None for indirect loss; no cap | Capped at the amount paid in the 12 months before the event (V-33) |
| New clauses | | Minimum age 18, indemnity, confidentiality, warranty disclaimer, promises about transfers outside India, no training of a competing service |
| No longer stated | Tenant isolation, encryption in transit, audit records, Databank consent and withdrawal, no use of protected characteristics, notice before erasure for inactivity, and that a signed order form overrides the Terms | |
| Address | Hyderabad courts only | Survey No. 64, Building No. 9, 13th Floor, Madhapur, and +91 8121 999 603. The Company page and footer keep Tower 9, Raheja Mindspace |

## 4. Open points and the publishing rule

1. The lawyer's review is outstanding (O-L1); when done it is recorded in `docs/verification/`.
2. The registered office is checked against the certificate (V-23).
3. Anyone who relies on "no marketing email" (the email provider's account description, for example) is told of the change.
4. The effective date in both documents, `assessment_terms_version` and `assessment_privacy_policy_version` move together in the release that changes the text. Otherwise a candidate's consent row would name the earlier text.

## 5. The text of 2026-12-22: what it adds, and the code behind it

| Where | Adds | Evidence |
|---|---|---|
| Terms 6 (new; the later sections move up by one) | Assessment rules, session recording, spoken answers (only in an assessment begun earlier), unfinished and ended assessments | `services/proctoring/phrasing.py`, `api/videos.py`, `workers/tasks_voice.py`, `services/proctoring/ingestion.py` |
| Terms 9 | What background verification asks, whom, and when it is described as confirmed | `services/bgv_autostart.py`, `services/bgv_form.py`, `services/bgv_runs.py` |
| Terms 10 and Plans & Pricing | What one report is and when it is used | `services/credit_reconciliation.py` |
| Terms 12 | Vivekium and V-HINT named among the protected materials | |
| Terms 20 | What happens to data when a company's account closes | `services/tenant_deletion.py` |
| Privacy 1 and 7 | The recording, the data lifecycle, what a deletion keeps, backups | `services/job_assessment_retention.py`, `services/erasure.py`, `infra/modules/database`, `infra/modules/storage`, `scripts/release/prune-snapshots.sh` |
| Privacy 11 | What a candidate can do in the portal, and where to write | `api/portal.py` |

**2026-12-23, built, release pending (W-89).** Section 6 of the Terms now says that one time limit covers all the questions and that new assessments have no spoken answers. The lawyer has not reviewed it (O-L1). At the release the effective date and `assessment_terms_version` move with it (section 2).

**Still to change before that release, not decided here:**

| Sentence | Why it is no longer true |
|---|---|
| Terms 6, "They can download it only where the candidate's choice about recorded video in the candidate portal allows it." | The consent that starts the assessment opens viewing and downloading of the recording, and a withdrawal closes both (W-96) |
| Terms 6, "An assessment is complete when the last question has been answered or its time has run out" and "leaves it and does not return, no V-HINT Analysis is prepared" | A paper is handed in by the candidate or at 60 minutes with every saved choice, so somebody who leaves still gets an analysis (W-89) |
| Privacy 7, "a V-HINT Analysis the candidate has allowed the employer to download" | The one consent now covers the report and the video (W-96) |

No price, refund term or commercial term changes. Removal of inactive profiles is off (`consent_auto_deletion_enabled`), so the policy does not promise it.
