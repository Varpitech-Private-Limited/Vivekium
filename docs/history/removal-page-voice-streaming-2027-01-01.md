# Removed: voice streaming from the page (2027-01-01)

Provenance only, never instructions.

**What it was.** The mic button opened the microphone itself, turned the sound into PCM in an audio worklet and sent it to the Sarvam relay, or straight to Amazon Transcribe as the fallback (W-106, W-107). After the last answer a screen showed the spoken text, a line could be marked "Heard wrongly", and the voice was then deleted before grading. An answer said whether it was typed, spoken or both, spoken answers had a shorter time, and a typed answer that appeared at once was noted. Chrome and Edge were allowed.

**Why it went.** Owner, 2027-01-01: no paid speech service, no sound sent to Vivekium, typed and spoken words are not told apart, and the assessment is for desktop Chrome or Safari on a Mac.

**What replaced it.** The browser's own recognition ([../spec/ASSESSMENT_FLOW.md](../spec/ASSESSMENT_FLOW.md) section 5). `frontend/components/assessment/voice-sweep.test.ts` keeps the old parts out of the frontend. The server routes, settings and infrastructure leave in the release after; until then the operations documents describe them.

**How to retrieve.** `git show d600301e:frontend/lib/assessment/sarvam-relay.ts`, `git show d600301e:frontend/lib/assessment/transcribe-stream.ts`, `git show d600301e:frontend/public/pcm-worklet.js`, `git show d600301e:frontend/components/assessment/voice-review.tsx`, `git show d600301e:docs/architecture/AI_INTERVIEW_DESIGN.md` (section 7).
