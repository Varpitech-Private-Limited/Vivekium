"""A short, content-free digest of model-invented text, for audit records.

Lives outside `miti/` on purpose: the scoring path imports no hash
(tests/test_hash_fallback_removed.py, the retired hashed grade). This digest
is never a score. It records WHICH invented ref an evaluator cited without
storing the text, which is the model's and may be the candidate's, and a NUL
or lone surrogate in it would abort a JSONB write.
"""
from __future__ import annotations

import hashlib


def ref_digest(ref: str) -> str:
    """Twelve hex characters of SHA-256 over the ref."""
    return hashlib.sha256(ref.encode("utf-8", "surrogatepass")).hexdigest()[:12]
