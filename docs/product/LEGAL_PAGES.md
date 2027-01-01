# Legal pages: the published text and its open points

**Status:** the owner's text of 2026-12-21 is published since 2026-12-22 ([record](../verification/OWNER_SPECS_RELEASE_2026-12-22.md)). No lawyer's review of it is recorded (OPEN O-L1). The additions in section 5 are released with W-88 on the owner's instruction of 2026-12-22; the lawyer has not reviewed them either. The assessment terms of W-106 (section 8) were released on 2026-12-25 and still need legal review.
**Rule:** later owner statements win. This text replaces the draft set of 5 November 2026 and the rulings listed in section 3.

## 1. Where the text lives

- One source, `frontend/lib/legal/documents.ts`: the Privacy Policy (15 sections, with the Cancellation and Refund Policy as section 14) and the Terms & Conditions (23 sections). The owner's text of 21 December 2026 is kept word for word, checked by `website-copy.test.tsx`; section 5 lists what the 2026-12-22 text adds and section 6 what the 2026-12-24 text changes (section 7: the website brief's edits).
- `/privacy` and `/terms` render it, and so does the card the portals open (`components/legal/`). `legal.test.tsx` checks that both read the same, that sections are numbered in order and that each page's contents list links to them.
- The assessment consent checkbox names "Terms of Service" and "Privacy Policy". Those names open the card; the Terms page itself is headed "Terms & Conditions". Since W-106 the full assessment terms sit above it in a scroll box (section 8).

## 2. Versions

A candidate agrees once per assessment, and the row stores `privacy_policy_version` and `terms_version` (`backend/app/core/config.py`). A change to the text moves the version, so each new assessment records the text it was shown. The current values are in `backend/app/core/config.py` (section 10). `consent_version` (`assessment_consent_version`) names the checkbox and the terms shown above it; `report_download_digest` is the digest of the download statement itself. Rows already written keep the version they were given.

## 3. What the new text changes, for the owner and the lawyer

| Subject | Earlier | Now |
|---|---|---|
| Employer's download of a candidate's reports | The Terms said the employer may view and download them for that job only, that the candidate can withdraw consent, and that reports and recording are removed when the job closes | Not stated in the Terms. The consent screen states the download rule beside the one tick, in the wording approved on 2026-12-16 (W-51), so the recorded consent rests on what the candidate was shown. Withdrawal is through Vivekium support since W-106; there is no control on the candidate's page |
| Recording | Terms: camera, microphone, transcription with only the text kept, blocked paste | Terms: stated in section 6 since 2026-12-22 (section 5 below). Since W-106 there is no recording and no camera; speech is turned into text as it is spoken and the voice is not stored (section 8) |
| Refunds | V-24: pro-rata for unused reports, no 7-day clause | Request within 7 days of payment, with deductions; paid within 10 working days |
| Cancellation | At any time, ending at the paid period | May not be available after activation, provisioning or delivery |
| Plan terms | Rollover, Trial and renewal written in the Terms | The Terms point to the Plans & Pricing page |
| Marketing email | "We do not send marketing email" | Promotional communications where permitted, with consent where required, and an opt-out |
| Grievances | Acknowledged in 7 days, answered in 30 | Acknowledged in 48 hours, addressed in the period the law sets. Grievance Officer of Varpitech Private Limited, no person named (section 7) |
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

## 6. The text of 2026-12-24 (W-89 and W-96)

Terms sections 6 and 10 change, and the Plans & Pricing page with section 10. The lawyer has not reviewed it (O-L1). The effective date (24 December 2026) and `assessment_terms_version` (`2026-12-24`) moved with it.

| Before | After |
|---|---|
| "The recording is stored, and the client organisation's hiring team for that job can view it." | "The recording is stored for the client organisation's hiring team for that job." The next sentence says when they can view it |
| "each question has its own time limit" | "one time limit covers all of its questions" |
| Nothing about pasting, or about when the time stops | "Copying, cutting, pasting and dragging text are blocked, and each attempt is recorded. The time stops while the assessment is paused for a lost camera or microphone, and it does not stop when the internet connection is lost." |
| "They can download it only where the candidate's choice about recorded video in the candidate portal allows it." | "They can view and download it only where the candidate's consent allows it." |
| "Where an assessment offers spoken answers, an answer" | "New assessments have no spoken answers. Where an assessment that began earlier offers them, an answer" |
| "An assessment is complete when the last question has been answered or its time has run out." | "An assessment is complete when the candidate submits it or its time has run out." |
| "If a candidate does not open an assessment, or leaves it and does not return, no V-HINT Analysis is prepared from it." | "If a candidate does not open an assessment, no V-HINT Analysis is prepared from it. If a candidate leaves an assessment and does not return, a V-HINT Analysis may be prepared from the answers already given." |
| Section 10 and the Plans & Pricing page: "the last question has been answered or its time has run out" | "the candidate has submitted it or its time has run out" |

**Why section 10 changed.** A report was charged when a paper was handed in, by the candidate or by the clock, and never when monitoring ended the session. Since W-106 a report is charged once when the interview completes ([../spec/BILLING.md](../spec/BILLING.md)).

**The Privacy Policy does not change.** Section 7 says an Analysis "the candidate has allowed the employer to download" can still be downloaded after the job closes. That stays true: the consent of W-96 names downloading, and a withdrawal closes it.

**Who is asked to agree again.** Nobody because of the date. The product stores no acceptance of the Terms for an account, and no screen compares versions at sign-in. A candidate agrees once for each assessment, before it starts, and that row stores the new version. A candidate who had agreed and not started is shown the consent again because the consent wording changed (W-96). One who had started is not asked, and keeps the wording and versions already accepted.

## 7. The website brief of 2026-12-24 (W-102)

In a separate commit for the company's lawyer, who has not reviewed it (O-L1); released 2026-12-24. No other legal wording changes.

| Place | Change |
|---|---|
| Privacy 12 | "Grievance Officer, Varpitech Private Limited" replaces the officer's name; email, address and telephone unchanged |
| Privacy 7 | Adds: "The same employer may keep a candidate's V-HINT Analysis and photo only where the candidate has agreed." |
| Terms 6 | An assessment that ends before completion, for any reason including loss of camera or microphone, is unfinished and uses no report |
| Terms 10 | Adds after the unfinished-assessment sentence that this includes one ended by a camera or microphone stop |
| Both | Effective date is the day the change goes live |

## 8. The start screen (2026-12-28)

**Status:** released (2026-12-28; the voice tick 2026-12-30); the voice words of section 13 are built, not yet released. **Legal review:** needed (O-L1; the build document of 27 December 2026, section 14, says a lawyer approves the start screen before real candidates use it). The start screen of the Final Build Document (section 5) replaces the W-106 assessment terms. Its text is `assessment_consent_text` in `backend/app/core/config.py`, word for word, with consent version `2027-01-01.1` (its last sentence lost the second voice, W-129: "We note if you leave the screen or paste text."; on 2026-12-30 its voice sentence moved to its own tick); the first checkbox reads "I agree, and the answers will be my own." The second, never ticked in advance and not needed to continue, is the voice consent, in the words of section 13. It is recorded in the consent catalogue as `assessment_audio` (version 3) with its time; without it the candidate types ([../spec/ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md) section 8). Terms 6 still says agreeing to the Terms consents to the voice; that sentence is for the lawyer to align (O-L1). The screen says only what is noted (leaving the screen, pasting text); it makes no claim that conduct changes a result, because nothing does (owner, 2026-12-28). The Terms of Service and Privacy Policy are named under the checkbox. The W-106 text it replaces: [../history/assessment-terms-w106.md](../history/assessment-terms-w106.md).

## 10. Audio only, 2026-12-28 (owner order)

**Legal review:** needed (O-L1). The build document of 27 December 2026 (section 14) says a lawyer must approve the start screen and the private answers before real candidates use them.

| Place | Change |
|---|---|
| Terms 6 | Adds the audio consent: speech is changed into text and then deleted automatically; answers are used only for this job and only by this employer; no video is recorded. The paragraph on videos from earlier assessments is removed |
| Privacy 1 and 7 | The voice is deleted once it is text; no video is recorded. One sentence keeps the deletion of any earlier recording when its job closes |
| Versions | Effective date of both pages, terms and privacy `2026-12-28`, consent `2026-12-28.2` (the start screen, section 8), so an assessment not yet started asks for agreement again |

## 11. Lost connection and credits, 2026-12-28 (Terms version `2026-12-28.2`)

**Legal review:** needed (O-L1). Terms 6 and 10 follow the build document of 27 December 2026 (section 5, "Lost internet"; section 11, credits) as built (`assessment_conversation/returns.py`, `services/credits.py`).

| Place | Change |
|---|---|
| Terms 6 | The time no longer "does not stop when the internet connection is lost": the answer is saved every few seconds and the time stops while the candidate is away; 90 seconds without a sign from the screen is a break; the candidate returns through the same link with a new one-time code by email and the interrupted question is replaced with a similar one; two returns within 24 hours, then the assessment ends with the voice deleted, no V-HINT Analysis and no credit. The sentence that a report may be prepared from an abandoned assessment is removed |
| Terms 10 | Credits are used only when a V-HINT report is ready and visible: 1, 2 or 4 by job level; none when the assessment is sent, completed, not completed or abandoned, or when the report fails. Replaces "used when the candidate completes the assessment" |
| Versions | `assessment_terms_version` `2026-12-28.2` (a second text on the effective date, so an assessment not yet started agrees to it); the effective date stays 28 December 2026 |

## 12. Candidate consents, 2026-12-30 (owner change document, B2)

| Place | Change |
|---|---|
| Create account | Shown once under the form, with no tick: "Your background verification stays in your account until you delete the account. A company can see it only with your consent." (`components/register-flow.tsx`) |
| Background verification | A company sees an inquiry result only through the candidate's `bgv_share_consents` row for that company; any other company sees "Not shared by the candidate" (`api/candidates.get_bgv_results`, `tests/test_bgv.py`, `tests/test_bgv_share_boundary.py`). Unchanged by this document, which it already met |
| Start screen | The voice consent is its own tick (section 8) |

## 9. What none of these changes touch

No price, refund term or commercial term changes. Removal of inactive profiles is off (`consent_auto_deletion_enabled`), so the policy does not promise it.

## 12. Records the hiring company keeps, 2026-12-29 (owner change document, A5 and A6)

**Legal review:** needed (O-L1). Effective date of both pages 30 December 2026; `assessment_privacy_policy_version` and `assessment_terms_version` `2026-12-30`, and `assessment_consent_version` `2026-12-30.1` (moved again on 2027-01-01, section 13) because it is dated no earlier than the pages it names (`tests/test_legal_versions_match.py`), so an assessment not yet started asks for agreement again.

| Place | Change |
|---|---|
| Privacy 4 | "used to assess and rank" becomes "used to assess" (Vivekium does not rank) |
| Privacy 7 | Background verification is no longer deleted 30 days after the job closes: it stays in the candidate's account until the candidate deletes the account. The photo sentence is replaced by the keeping rule (employee: may keep; otherwise only for the period the candidate chose, or as a law requires, then delete). Added at the end: "Records kept by the hiring company", in three paragraphs |
| Terms 4 | Added at the end: "Assessment records downloaded by the client", the keeping periods, resumes as the client's own records, and the client's sole responsibility under the Digital Personal Data Protection Act, 2023 |
| Terms 6 and 10 | Unchanged |

The product's 30-day deletion still removes background verification until the product lane's B1 change lands; the Privacy text describes the owner's decided rule.

## 13. The browser changes the voice into text, 2027-01-01 (owner order)

**Legal review:** needed (O-L1). Effective date of both pages 1 January 2027; the server's versions follow (`2027-01-01`, consent `2027-01-01.1`), so an assessment not yet started asks for agreement again. The sentence everywhere: "If you speak, your browser changes your voice into text. Depending on your device, this happens on your computer or through the speech service of Google (Chrome) or Apple (Safari), under their terms. Vivekium receives and stores only the text."

| Place | Change |
|---|---|
| Terms 6 | The speech providers (Sarvam AI, Amazon Web Services) and the deletion of the voice go; the sentence above replaces them in the speech paragraph and the audio consent. An assessment that ends after a lost connection no longer says the voice is deleted, as Vivekium never has it |
| Privacy 1 and 7 | The same: no speech provider of Vivekium, no voice received, the text kept as the answer |
| Start screen | "You may speak or type." is followed by the sentence, and the voice tick (section 8) is "I agree to use my voice on these terms." and the sentence |
