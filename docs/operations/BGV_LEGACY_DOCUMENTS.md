# Legacy candidate verification documents: retirement, retention and erasure plan

**Status:** current. The upload is retired (code change done). Retention is **decided** (V-47): files already stored are kept until the candidate deletes their profile, and no purge is run. Nothing is deleted by the retirement.

## What changed

The My Profile page no longer shows the "verification documents" card (academic certificate and address proof upload). `POST /api/v1/bgv/me/documents` was removed together with its validation, storage and limit code and the two settings that bounded it (`bgv_document_max_bytes`, `bgv_documents_max_per_type`). The "document readiness" answer (all ready, some pending, and so on) is a question on the application form and is untouched. Employer-driven background verification (employment history, HR verification emails, the recruiter `/candidates/{id}/bgv` view) is a separate workflow and is untouched.

What remains, deliberately:

| Surface | Purpose |
|---|---|
| `GET /bgv/me/documents` | A candidate can list files they uploaded earlier (no object key is returned). No screen uses it. |
| `DELETE /bgv/me/documents/{id}` | A candidate can withdraw one of their own files; the row goes, then the object once no other row names it, confirmed by a HEAD. |
| `bgv_documents.candidate_document_keys` | Profile deletion (`erasure.candidate_object_keys`) reaches the stored bytes. A file another candidate also uploaded stays until the last of them is erased. |

There is no recruiter or company route to these files, and there never was one: no consent record exists for sharing a degree certificate with a customer. Companies see the readiness answer only, never document bytes.

## What exists in storage

- Table `candidate_bgv_documents` (tenant-free, one row per file, `object_key`, `sha256`, filename, size, `uploaded_at`), created by migration 0114.
- Objects under the private bucket prefix `bgv-documents/<sha256>`, content addressed (two identical uploads share one object).

## Retention and erasure (decided, V-47)

1. **Done:** stop collecting. Files already stored are kept; no sweep, no migration, no deletion.
2. **Inventory (operator, read only):** count rows and distinct objects, and group by `uploaded_at` month. A SQL count against `candidate_bgv_documents` and an S3 list of the prefix are enough. Record the totals in `docs/verification/` with no filenames or candidate identities.
3. **Rule:** a file is kept until the candidate deletes their profile (erasure already reaches the bytes) or withdraws that file (`DELETE /bgv/me/documents/{id}`). No purge is scheduled and none is run.
4. **Schema:** a drop of `candidate_bgv_documents` is not part of this rule. If it is ever needed, it is a separate migration that counts first and raises if rows remain (see [../engineering/database.md](../engineering/database.md)).
5. **Backups:** erased rows and objects persist in database snapshots and object versions until their own lifecycle expires them; the privacy text says so.

## Verification

- `backend/tests/test_bgv_documents.py`: no upload method on the path (405 and absent from OpenAPI), listing carries no object key, withdrawal removes the bytes, erasure removes the bytes (HEAD), documents gate nothing.
- `backend/tests/test_bgv_documents_retired.py`: no live reference to the removed upload code, settings or card.
- `backend/tests/test_candidate_audience_consistency.py`: both remaining routes are candidate-audience only.
