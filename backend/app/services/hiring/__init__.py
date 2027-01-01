"""The three-layer hiring intelligence framework (spec-doc5 Part A).

    sutra                the Skills draft and the hidden assessment context
    ontology             vocabulary equivalence, so a synonym is not a gap
    gates                G1-G4
    runbook_data         the Runbook values as YAML, read through one loader

DELIBERATELY IMPORT-LIGHT. Nothing here imports `app.models`, a session, or the
router, so the whole framework can be reasoned about and tested without standing
up a database or a provider. `services/ppi.py` and `services/miti/` are the
layers that bind it to rows and to models -- the same separation
`config/llm_providers.py` keeps from `services/llm_router.py`, and for the same
reason: policy that can only be exercised through I/O is policy nobody reviews.
"""
