# Removed: the second-voice check (2026-12-28)

Provenance only, never instructions.

**What it was.** When Transcribe streaming (the voice fallback) ran, the presigned URL asked for speaker labels (`&show-speaker-label=true`). The browser emitted `SECOND_VOICE_HEARD` once per stream whose words carried a second speaker. The catalog filed it under an `audio` group (`GROUP_AUDIO`), and the Conversation notes showed it as a "Sound" check: "Another voice was heard three times." in findings and "Another voice was heard" in the activity log. Rows stored before 2026-12-28 under `SECOND_VOICE_DETECTED` mapped onto it. The V-HINT notes table had a "Second voice" row, and the consent text and `candidate_rules` said "We note if you leave the screen, paste text, or if another voice is heard." (consent version `2026-12-28.2`). Sarvam, the primary voice provider, gives no speaker labels, so on Sarvam nothing was checked.

**Why it went.** Owner, 2026-12-28 (register W-129, answers O-F3): the check could run only on the Transcribe fallback, so it treated candidates differently depending on which speech service ran.

**What replaced it.** Nothing. The Transcribe URL asks for no speaker labels. A client sending either identifier is refused at the schema; a stored row under either is skipped by the notes (never shown, never an error). The findings carry only `screen_browser` and `answer_patterns` (`camera` stays empty for notes stored before). The consent text ends "We note if you leave the screen or paste text." (consent version `2026-12-28.3`). Notes already stored are never rewritten. `backend/tests/test_second_voice_removed.py` keeps it out.

**How to retrieve.** `git show 51150086:backend/app/services/proctoring/catalog.py`, `git show 51150086:backend/app/services/proctoring/phrasing.py`, `git show 51150086:backend/app/services/voice_stream.py`, `git show 51150086:docs/spec/PROCTORING.md`.
