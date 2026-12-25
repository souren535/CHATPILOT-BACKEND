"""add project conversation isolation

Revision ID: a9af39a404b2
Revises: b6bc438155af
Create Date: 2026-12-24 17:13:00.659903
"""
from typing import Sequence, Union

from alembic import context, op
from sqlalchemy import text


# revision identifiers, used by Alembic.
revision: str = "a9af39a404b2"
down_revision: Union[str, None] = "b6bc438155af"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if not context.is_offline_mode():
        connection = op.get_bind()
        invalid_rows = connection.execute(
            text(
                """
                SELECT count(*)
                FROM conversations AS conversation
                LEFT JOIN projects AS project
                    ON project.id = conversation.project_id
                WHERE conversation.project_id IS NOT NULL
                  AND (
                      project.id IS NULL
                      OR project.owner_id <> conversation.owner_id
                  )
                """
            )
        ).scalar_one()
        if invalid_rows:
            raise RuntimeError(
                "Cannot add project conversation isolation: "
                f"{invalid_rows} conversation(s) reference a missing project "
                "or a project owned by another user."
            )

    op.create_unique_constraint(
        "uq_project_id_owner", "projects", ["id", "owner_id"]
    )
    op.drop_constraint(
        op.f("conversations_project_id_fkey"),
        "conversations",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "fk_conversations_project_owner_projects",
        "conversations",
        "projects",
        ["project_id", "owner_id"],
        ["id", "owner_id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_conversations_project_owner_projects",
        "conversations",
        type_="foreignkey",
    )
    op.create_foreign_key(
        op.f("conversations_project_id_fkey"),
        "conversations",
        "projects",
        ["project_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.drop_constraint(
        "uq_project_id_owner",
        "projects",
        type_="unique",
    )
