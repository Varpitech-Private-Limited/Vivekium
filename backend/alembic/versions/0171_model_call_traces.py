"""One trace row per model call (Humalligence O1).

Revision ID: 0171_model_call_traces
Revises: 0170_perf_indexes

`agent_execution_traces` existed with no writer. The router now writes one row
per logical model call (`agent_type = 'model_call'`), so the columns below are
what a call needs that an agent run did not: the model id and tier that served
it, the prompt version, the vendor's token counts (input, cached input, output),
the reasoning effort sent, how many retries it spent and the outcome class.

No candidate text, by construction: every new column is an identifier, a count
or a short label. Additive and nullable, so existing rows stay valid.

The index serves the per-company daily spend check (S5) and the daily health
report (O2), both of which read "this tenant's model calls since midnight".
"""
from __future__ import annotations

from alembic import op

revision = "0171_model_call_traces"
down_revision = "0170_perf_indexes"
branch_labels = None
depends_on = None

COLUMNS = (
    ("model_id", "varchar(64)"),
    ("model_tier", "varchar(16)"),
    ("prompt_version", "varchar(80)"),
    ("input_tokens", "integer"),
    ("cached_input_tokens", "integer"),
    ("output_tokens", "integer"),
    ("reasoning_effort", "varchar(16)"),
    ("retries", "integer"),
    ("outcome_class", "varchar(32)"),
    ("schema_mode", "varchar(16)"),
)


def upgrade() -> None:
    for name, kind in COLUMNS:
        op.execute(f"ALTER TABLE agent_execution_traces ADD COLUMN IF NOT EXISTS {name} {kind}")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_agent_traces_model_calls ON agent_execution_traces "
        "(tenant_id, created_at) WHERE agent_type = 'model_call'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_agent_traces_model_calls")
    for name, _ in reversed(COLUMNS):
        op.execute(f"ALTER TABLE agent_execution_traces DROP COLUMN IF EXISTS {name}")
