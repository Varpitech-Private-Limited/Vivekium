# Superseded and resolved decisions removed from the current documents (2026-12-09)

- **What:** text removed from the current documents because a later owner decision replaced it, or because a conflict or open question was answered. The decisions themselves are in [../decisions/REGISTER.md](../decisions/REGISTER.md) (V-16 to V-51, and the rows they replace).
- **When:** 2026-12-09.
- **Why removed:** current documents hold no obsolete text (documentation policy, rule 4).
- **Where the old text is:** `git show bafc5b0e:<path>`, the last commit before these changes.

## Entries

| Old text | Where it was | Why obsolete | Replaced by |
|---|---|---|---|
| "Moderately Matching" as the overall phrase; four grades with one scale for every report | `PRODUCT.md`, `REGISTER.md` P-03, `docs/spec/V_HINT_ANALYSIS.md` | The owner chose Partly Matching everywhere and two word sets | V-17, V-18 |
| "PRISM Report", "Vivekium Profile", "Vivekium Report" | All current documents | One name for the report | V-16 |
| U-03: no sample report on the landing page | `REGISTER.md`, `LANDING_PAGE.md` | Replaced by the 7 December guidelines | V-15 |
| Q-37, Q-38, Q-39 defaults on the landing page (demo request, log-in heading, founder cards) | `REGISTER.md` L-02, `LANDING_PAGE.md` | Answered in the 7 December rule book and in V-44 and V-41 | L-02, V-41 |
| "Varpitech LLP" as the company name | `CLAUDE.md`, `docs/history/intern-2026-12-15.md`, `REGISTER.md` P-01 | The legal name is Varpitech Private Limited | V-22 |
| Legal conflict table (entity, office, grievance officer, contact address, portable BGV, liability cap, minimum age, refunds, government numbers, offer gate) | `docs/product/LEGAL_PAGES.md` section 2 | Each conflict is answered | V-22 to V-27, V-32 to V-34, V-44 |
| The Amazon Bedrock vendor design (Bedrock replaces OpenAI and Voyage) | `CLOUD_WORKLOADS`, `AI_DESIGN`, `DEVOPS_DELIVERY`, `rebuild-prompt`, `intern.md`, `README` | Withdrawn 2026-12-08 | A-32 |
| Rows A-26, A-27 and A-28 (Bedrock-only vendor rules) and the Bedrock wording of A-29 and I-43 | `REGISTER.md` | Withdrawn 2026-12-08 | A-32 |
| The earlier task split between terra and luna (A-28) | `docs/architecture/AI_DESIGN.md` | Withdrawn; re-decided | V-43 |
| Paid-plan requirement for Bedrock Marketplace billing | `docs/operations/INFRA_TOPOLOGY.md` | Bedrock withdrawn | A-32 |
| Row D11 (enforce `main` protection for administrators) | `docs/architecture/DEVOPS_DELIVERY.md` | Withdrawn by I-42 | I-42 |
| P-08: session media deleted 90 days after the session, or at closure | `REGISTER.md`, `docs/spec/PROCTORING.md` | Replaced by the owner's answer | V-30, V-49 |
| Demo-mode "delete it" recommendation | `docs/decisions/OPEN.md` | Not chosen | V-50 |
| Open questions Q-30, Q-34, Q-36, Q-41, Q-58, Q-59, Q-60, Q-64 to Q-66, Q-71 to Q-79 | `docs/decisions/OPEN.md` | Answered on 2026-12-09 | V-29 to V-51 |
| Resolved contradictions X-01 to X-28 | `docs/decisions/OPEN.md` section D | Each was resolved or answered | The register rows named in each entry (see `git show bafc5b0e:docs/decisions/OPEN.md`) |
| Recommendation text in open questions | `docs/decisions/OPEN.md` | Recommendations were not asked for and are not decisions | Removed with the questions |
| "Waits for Q-nn" notes and open-item tables | `REGISTER.md` rows 22 to 29, `LANDING_PAGE.md` section 9, `V_HINT_ANALYSIS.md` section 16, `rebuild/phase-4-v-hint.md` section 2 | Each question is answered | V-17 to V-51 (rows as cited) |
| "Open, Q-71" statuses in the landing conflict table; "Q-36" and "Q-39" rows | `LANDING_PAGE.md` section 6 | Answered | V-35 to V-37, V-41, V-48 |
| First draft of the legal conflict table and "legal name to confirm" | `LEGAL_PAGES.md`, `PRD.md` | Answered | V-22 to V-27, V-32 to V-34, V-44 |
| Bedrock Marketplace agreements listed as done under I-48 | `REGISTER.md` I-48 | Withdrawn 2026-12-08 | A-32 |
| "Draft for Tech Lead review" status of the V-HINT spec | `V_HINT_ANALYSIS.md` | Accepted with its open items marked | V-42 |
| "Q-41" and "Q-58" in the rebuild prompt; "Q-58" and "Q-59" in phase 3 and the demo-mode status | `rebuild-prompt.md`, `rebuild/phase-3.md`, `operations/DEMO_MODE.md` | Answered | V-49, V-50, V-51 |
| "PRISM Report", "three radar charts", "Moderately Matching", "Varpitech LLP" in the README | `README.md` | One name, word set and legal entity | V-16, V-17, V-22 |

## Name server move to Route 53

Planned in I-44 (2026-12-02) and done once; obsolete 2026-12-09 after the delegated zone's account was suspended. Replaced by I-53. Record: [DNS_DELEGATION_2026-12-02.md](verification/DNS_DELEGATION_2026-12-02.md).
