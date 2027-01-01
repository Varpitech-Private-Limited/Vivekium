"""One candidate, one mobile number, one account.

Revision ID: 0183_candidate_mobile
Revises: 0178_retention_consent

Owner change document of 2026-12-31, section 11. Additive only.

`users.candidate_mobile`: a candidate's own mobile in one comparable form, and
a partial unique index over it, so two sign-ups at the same moment cannot both
take one number. A public demo row and a real one never collide.

Existing accounts: `users.phone` was free text that nothing kept unique. Each
candidate account that holds a readable mobile gets it here, and where several
accounts hold the same one the OLDEST keeps it and the others stay NULL. So the
index can never fail on existing data, nobody is blocked, and a number in use
today still refuses a second account. `users.phone` is not touched.
"""
from __future__ import annotations

import re

import sqlalchemy as sa
from alembic import op

revision = "0183_candidate_mobile"
down_revision = "0178_retention_consent"
branch_labels = None
depends_on = None


def _canonical(value: str) -> str | None:
    """`phone_numbers.canonical_mobile` as it stood on this date. A migration
    keeps its own copy: it must give the same answer whenever it is run."""
    raw = re.sub(r"[\s\-().\u200b-\u200f\u2010-\u2015\u202a-\u202e\u2060-\u2069\ufeff]", "", value)
    if raw.startswith("00"):
        raw = "+" + raw[2:]
    if not raw.startswith("+"):
        digits = raw.lstrip("0")
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        raw = "+91" + digits
    if raw.startswith("+91"):
        raw = "+91" + raw[3:].lstrip("0")
        return raw if re.fullmatch(r"\+91[6-9][0-9]{9}", raw) else None
    return raw if re.fullmatch(r"\+[1-9][0-9]{7,14}", raw) else None


def backfill(bind: sa.Connection) -> None:
    held: set[tuple[str, bool]] = set()
    for row in bind.execute(
        sa.text(
            "SELECT id, phone, public_demo FROM users "
            "WHERE role = 'candidate' AND phone IS NOT NULL ORDER BY created_at, id"
        )
    ).all():
        number = _canonical(row.phone)
        if number is None or (number, row.public_demo) in held:
            continue
        held.add((number, row.public_demo))
        bind.execute(
            sa.text("UPDATE users SET candidate_mobile = :number WHERE id = :id"),
            {"number": number, "id": row.id},
        )


def upgrade() -> None:
    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    op.add_column("users", sa.Column("candidate_mobile", sa.String(16), nullable=True))
    backfill(op.get_bind())
    op.execute(
        "CREATE UNIQUE INDEX uq_users_candidate_mobile ON users (candidate_mobile, public_demo) "
        "WHERE role = 'candidate' AND candidate_mobile IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX uq_users_candidate_mobile")
    op.drop_column("users", "candidate_mobile")
