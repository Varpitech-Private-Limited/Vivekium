# Session recording

**Status:** current, released 2026-12-14; the sharing rule is built, release pending (W-96). **Reviewed:** 2026-12-23. Register: V-30, V-31, V-49, W-96, W-98, P-32, P-33.

## Required (owner, 2026-11-30)

1. Every assessment records video with audio, as one MP4 file.
2. The file is compressed and stored in S3. Only the compressed file is stored, to keep storage cost low.
3. In the company workspace (since W-98 also in every row of the candidates table) the recruiter presses a button to watch the proctoring video with its audio, usually after a doubt raised by the report.
4. The browser loads the video and decompresses it (a short buffering wait), then plays it. The recruiter may download it.
5. Nothing decompressed is stored. It lasts only while the browser session lasts; pressing the button again loads it again.
6. Compression and viewing must work smoothly and be handled properly.
7. The recording is evidence for a person. Nothing is detected or scored from it (P-32).

The stored compressed file is removed at job closure (V-30); the viewing copy ends with the browser session (V-49).

## Design reading

The browser's own video decoder is the decompression step: the recruiter's browser fetches the compressed MP4 and plays it, with no server-side unpacked copy and no extra archive layer. The view link must tell the browser not to cache the file to disk. A downloaded file is the recruiter's own copy.

## Built today

| Step | Behaviour |
|---|---|
| Capture | Browser records WebM segments, at most 640x360, 400 kbit/s video and 48 kbit/s audio; the browser uploads parts straight to S3 on signed links |
| Processing | `pickready.process_assessment_video` joins the segments and encodes H.264 (CRF 28) with AAC audio into `assessment-compressed/.../assessment.mp4` |
| Storage | The compressed MP4 is kept; raw segments are deleted. Removed when the job closes (V-30); the viewing copy is never stored by the browser (V-49) |
| View | Preview video mints a presigned link that lives 300 seconds (built, release pending; 3 hours live) and is served `Cache-Control: no-store`, the browser fetches the whole MP4 into memory with the HTTP cache skipped while a loading line shows, then plays it from a blob URL that is revoked when the player closes or the page section unmounts (`frontend/components/assessment-video-section.tsx`). No server-side unpacked copy exists |
| Who may watch and download | `services/report_access.sharing`, the decision the report uses: the consent that starts the assessment opens both, a refusal or withdrawal closes both ([V_HINT_ANALYSIS.md](V_HINT_ANALYSIS.md) section 11) |
| Download | A presigned attachment link that lives 300 seconds (built, release pending; 15 minutes live), audited |

This shape meets the requirements.

Observation for the plan: processing re-encodes audio at 96 kbit/s although capture is 48 kbit/s.
