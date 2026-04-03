"""Add accepted ETD emerging skills

Revision ID: 003_accepted_skills
Revises: 002_cert_meta
Create Date: 2026-04-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "003_accepted_skills"
down_revision: Union[str, None] = "002_cert_meta"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "accepted_emerging_skills" not in tables:
        op.create_table(
            "accepted_emerging_skills",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("sector", sa.String(length=50), nullable=False),
            sa.Column("canonical_skill_name", sa.Text(), nullable=False),
            sa.Column("normalized_skill_name", sa.String(length=255), nullable=False),
            sa.Column("raw_skill_name", sa.Text(), nullable=True),
            sa.Column(
                "source", sa.String(length=20), nullable=False, server_default="etd"
            ),
            sa.Column("top_keywords", sa.JSON(), nullable=True),
            sa.Column("average_score", sa.Float(), nullable=True),
            sa.Column("occupation_id", sa.Integer(), nullable=True),
            sa.Column("industry_id", sa.Integer(), nullable=True),
            sa.Column("trend_id", sa.Integer(), nullable=True),
            sa.Column(
                "accepted_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.Column(
                "created_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.ForeignKeyConstraint(["occupation_id"], ["occupations.id"]),
            sa.ForeignKeyConstraint(["industry_id"], ["industries.id"]),
            sa.ForeignKeyConstraint(["trend_id"], ["technology_trends.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "sector",
                "normalized_skill_name",
                name="uq_accepted_skill_sector_normalized",
            ),
        )

    accepted_indexes = {
        index["name"] for index in inspector.get_indexes("accepted_emerging_skills")
    }
    if "ix_accepted_emerging_skills_sector" not in accepted_indexes:
        op.create_index(
            "ix_accepted_emerging_skills_sector",
            "accepted_emerging_skills",
            ["sector"],
        )
    if "ix_accepted_emerging_skills_normalized_skill_name" not in accepted_indexes:
        op.create_index(
            "ix_accepted_emerging_skills_normalized_skill_name",
            "accepted_emerging_skills",
            ["normalized_skill_name"],
        )
    if "ix_accepted_emerging_skills_source" not in accepted_indexes:
        op.create_index(
            "ix_accepted_emerging_skills_source",
            "accepted_emerging_skills",
            ["source"],
        )
    if "ix_accepted_emerging_skills_occupation_id" not in accepted_indexes:
        op.create_index(
            "ix_accepted_emerging_skills_occupation_id",
            "accepted_emerging_skills",
            ["occupation_id"],
        )
    if "ix_accepted_emerging_skills_industry_id" not in accepted_indexes:
        op.create_index(
            "ix_accepted_emerging_skills_industry_id",
            "accepted_emerging_skills",
            ["industry_id"],
        )
    if "ix_accepted_emerging_skills_trend_id" not in accepted_indexes:
        op.create_index(
            "ix_accepted_emerging_skills_trend_id",
            "accepted_emerging_skills",
            ["trend_id"],
        )
    if "ix_accepted_emerging_skills_accepted_at" not in accepted_indexes:
        op.create_index(
            "ix_accepted_emerging_skills_accepted_at",
            "accepted_emerging_skills",
            ["accepted_at"],
        )

    emerging_task_columns = {
        column["name"] for column in inspector.get_columns("emerging_tasks")
    }
    if "accepted_skill_id" not in emerging_task_columns:
        op.add_column(
            "emerging_tasks",
            sa.Column("accepted_skill_id", sa.Integer(), nullable=True),
        )

    task_indexes = {index["name"] for index in inspector.get_indexes("emerging_tasks")}
    if "ix_emerging_tasks_accepted_skill_id" not in task_indexes:
        op.create_index(
            "ix_emerging_tasks_accepted_skill_id",
            "emerging_tasks",
            ["accepted_skill_id"],
        )

    task_foreign_keys = {
        fk["name"] for fk in inspector.get_foreign_keys("emerging_tasks") if fk.get("name")
    }
    if "fk_emerging_tasks_accepted_skill_id" not in task_foreign_keys:
        op.create_foreign_key(
            "fk_emerging_tasks_accepted_skill_id",
            "emerging_tasks",
            "accepted_emerging_skills",
            ["accepted_skill_id"],
            ["id"],
        )


def downgrade() -> None:
    op.drop_constraint(
        "fk_emerging_tasks_accepted_skill_id",
        "emerging_tasks",
        type_="foreignkey",
    )
    op.drop_index("ix_emerging_tasks_accepted_skill_id", table_name="emerging_tasks")
    op.drop_column("emerging_tasks", "accepted_skill_id")

    op.drop_index(
        "ix_accepted_emerging_skills_accepted_at",
        table_name="accepted_emerging_skills",
    )
    op.drop_index(
        "ix_accepted_emerging_skills_trend_id",
        table_name="accepted_emerging_skills",
    )
    op.drop_index(
        "ix_accepted_emerging_skills_industry_id",
        table_name="accepted_emerging_skills",
    )
    op.drop_index(
        "ix_accepted_emerging_skills_occupation_id",
        table_name="accepted_emerging_skills",
    )
    op.drop_index(
        "ix_accepted_emerging_skills_source",
        table_name="accepted_emerging_skills",
    )
    op.drop_index(
        "ix_accepted_emerging_skills_normalized_skill_name",
        table_name="accepted_emerging_skills",
    )
    op.drop_index(
        "ix_accepted_emerging_skills_sector",
        table_name="accepted_emerging_skills",
    )
    op.drop_table("accepted_emerging_skills")
