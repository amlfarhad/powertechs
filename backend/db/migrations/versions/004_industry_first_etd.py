"""Make ETD task persistence industry-first

Revision ID: 004_industry_first_etd
Revises: 003_accepted_skills
Create Date: 2026-04-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "004_industry_first_etd"
down_revision: Union[str, None] = "003_accepted_skills"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    task_columns = {column["name"]: column for column in inspector.get_columns("emerging_tasks")}

    if "sector" not in task_columns:
        op.add_column(
            "emerging_tasks",
            sa.Column("sector", sa.String(length=50), nullable=True),
        )

    op.execute(
        """
        UPDATE emerging_tasks AS task
        SET sector = occupation.sector
        FROM occupations AS occupation
        WHERE task.sector IS NULL
          AND task.occupation_id = occupation.id
        """
    )

    if "accepted_emerging_skills" in tables:
        op.execute(
            """
            UPDATE emerging_tasks AS task
            SET sector = accepted.sector
            FROM accepted_emerging_skills AS accepted
            WHERE task.sector IS NULL
              AND task.accepted_skill_id = accepted.id
            """
        )

    if "industries" in tables:
        op.execute(
            """
            UPDATE emerging_tasks AS task
            SET sector = industry.sector
            FROM industries AS industry
            WHERE task.sector IS NULL
              AND task.industry_id = industry.id
            """
        )

    task_indexes = {index["name"] for index in inspector.get_indexes("emerging_tasks")}
    if "ix_emerging_tasks_sector" not in task_indexes:
        op.create_index("ix_emerging_tasks_sector", "emerging_tasks", ["sector"])

    occupation_column = task_columns.get("occupation_id")
    if occupation_column and not occupation_column.get("nullable", False):
        op.alter_column(
            "emerging_tasks",
            "occupation_id",
            existing_type=sa.Integer(),
            nullable=True,
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    task_columns = {column["name"]: column for column in inspector.get_columns("emerging_tasks")}
    task_indexes = {index["name"] for index in inspector.get_indexes("emerging_tasks")}

    if task_columns.get("occupation_id", {}).get("nullable", True):
        op.execute("DELETE FROM emerging_tasks WHERE occupation_id IS NULL")
        op.alter_column(
            "emerging_tasks",
            "occupation_id",
            existing_type=sa.Integer(),
            nullable=False,
        )

    if "ix_emerging_tasks_sector" in task_indexes:
        op.drop_index("ix_emerging_tasks_sector", table_name="emerging_tasks")

    if "sector" in task_columns:
        op.drop_column("emerging_tasks", "sector")
