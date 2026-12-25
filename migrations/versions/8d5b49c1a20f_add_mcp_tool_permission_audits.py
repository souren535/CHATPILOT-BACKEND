"""add MCP tool permission audit records

Revision ID: 8d5b49c1a20f
Revises: 4718a4855721
Create Date: 2026-12-21
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8d5b49c1a20f"
down_revision: Union[str, None] = "4718a4855721"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "mcp_tool_permission_audits",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tool_id", sa.UUID(), nullable=False),
        sa.Column("changed_by", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("previous_values", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("new_values", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["changed_by"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tool_id"], ["mcp_tools.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_mcp_tool_permission_audits_changed_by"), "mcp_tool_permission_audits", ["changed_by"])
    op.create_index(op.f("ix_mcp_tool_permission_audits_tool_id"), "mcp_tool_permission_audits", ["tool_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_mcp_tool_permission_audits_tool_id"), table_name="mcp_tool_permission_audits")
    op.drop_index(op.f("ix_mcp_tool_permission_audits_changed_by"), table_name="mcp_tool_permission_audits")
    op.drop_table("mcp_tool_permission_audits")
