# Removal: the bank compliance slot (2026-12-21)

Owner walkthrough of 2026-12-21 (image 9): the bank-details compliance slot is removed. The compliance record is six slots: GSTIN, PAN, TAN, signed agreement, purchase order, MSME.

- Migration `0155_research_company_facts` deletes the slot's rows (each logged with its tenant and object key) and narrows `ck_compliance_documents_type` to six types. Deleted rather than hidden: a hidden row is a record nobody can see, replace or withdraw, and hiding needs a filter on every read for the life of the table.
- Stored objects are not touched. They are content-addressed and the remove route has never deleted bytes, so an operator can recover a file from storage.
- Sweep: `backend/tests/test_bank_slot_retired.py`.
