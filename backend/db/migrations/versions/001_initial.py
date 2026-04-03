"""Initial schema

Revision ID: 001_initial
Revises:
Create Date: 2026-04-01

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Industries table
    op.create_table(
        "industries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("naics_code", sa.String(10), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("sector", sa.String(50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("naics_code"),
    )
    op.create_index("ix_industries_naics_code", "industries", ["naics_code"])
    op.create_index("ix_industries_sector", "industries", ["sector"])

    # Occupations table
    op.create_table(
        "occupations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("soc_code", sa.String(15), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("sector", sa.String(50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("soc_code"),
    )
    op.create_index("ix_occupations_soc_code", "occupations", ["soc_code"])
    op.create_index("ix_occupations_sector", "occupations", ["sector"])

    # Technology trends table
    op.create_table(
        "technology_trends",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_technology_trends_category", "technology_trends", ["category"])

    # Computation runs table (needed before computed_results for FK)
    op.create_table(
        "computation_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("triggered_by", sa.String(50), nullable=False),
        sa.Column("task_count", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("progress", sa.Integer(), nullable=True),
        sa.Column("current_step", sa.String(100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_computation_runs_status", "computation_runs", ["status"])

    # Emerging tasks table
    op.create_table(
        "emerging_tasks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("occupation_id", sa.Integer(), nullable=False),
        sa.Column("industry_id", sa.Integer(), nullable=True),
        sa.Column("trend_id", sa.Integer(), nullable=True),
        sa.Column("task_statement", sa.Text(), nullable=False),
        sa.Column("domain_source", sa.String(50), nullable=False),
        sa.Column("relevance_score", sa.Float(), nullable=True),
        sa.Column("importance_score", sa.Float(), nullable=True),
        sa.Column("clarity_score", sa.Float(), nullable=True),
        sa.Column("novelty_score", sa.Float(), nullable=True),
        sa.Column("overall_score", sa.Float(), nullable=True),
        sa.Column("time_horizon", sa.String(20), nullable=True),
        sa.Column("validated", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("validation_notes", sa.Text(), nullable=True),
        sa.Column("cluster_id", sa.Integer(), nullable=True),
        sa.Column("clustered_skill_name", sa.Text(), nullable=True),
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
    )
    op.create_index(
        "ix_emerging_tasks_occupation_id", "emerging_tasks", ["occupation_id"]
    )
    op.create_index("ix_emerging_tasks_industry_id", "emerging_tasks", ["industry_id"])
    op.create_index("ix_emerging_tasks_trend_id", "emerging_tasks", ["trend_id"])
    op.create_index("ix_emerging_tasks_validated", "emerging_tasks", ["validated"])
    op.create_index(
        "ix_emerging_tasks_overall_score", "emerging_tasks", ["overall_score"]
    )
    op.create_index("ix_emerging_tasks_cluster_id", "emerging_tasks", ["cluster_id"])

    # Certifications table
    op.create_table(
        "certifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("provider", sa.Text(), nullable=True),
        sa.Column("sector", sa.String(50), nullable=False),
        sa.Column("skills_covered", sa.JSON(), nullable=True),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("cost_estimate", sa.Float(), nullable=True),
        sa.Column("duration_hours", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_certifications_sector", "certifications", ["sector"])

    # Workforce transitions table
    op.create_table(
        "workforce_transitions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("archetype", sa.String(100), nullable=False),
        sa.Column("from_occupation_id", sa.Integer(), nullable=False),
        sa.Column("to_occupation_id", sa.Integer(), nullable=False),
        sa.Column("skills_to_learn", sa.JSON(), nullable=True),
        sa.Column("skills_to_unlearn", sa.JSON(), nullable=True),
        sa.Column("time_months", sa.Integer(), nullable=True),
        sa.Column("cost_estimate", sa.Float(), nullable=True),
        sa.Column("difficulty", sa.String(20), nullable=True),
        sa.ForeignKeyConstraint(["from_occupation_id"], ["occupations.id"]),
        sa.ForeignKeyConstraint(["to_occupation_id"], ["occupations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_workforce_transitions_archetype", "workforce_transitions", ["archetype"]
    )

    # Employment data table
    op.create_table(
        "employment_data",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("occupation_id", sa.Integer(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("ca_employment", sa.Integer(), nullable=True),
        sa.Column("national_employment", sa.Integer(), nullable=True),
        sa.Column("projected_openings", sa.Integer(), nullable=True),
        sa.Column("lq", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["occupation_id"], ["occupations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("occupation_id", "year", name="uq_employment_occ_year"),
    )
    op.create_index(
        "ix_employment_data_occupation_id", "employment_data", ["occupation_id"]
    )
    op.create_index("ix_employment_data_year", "employment_data", ["year"])

    # France macro decomposition table
    op.create_table(
        "france_macro_decomp",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sector", sa.String(50), nullable=False),
        sa.Column("subsector", sa.Text(), nullable=False),
        sa.Column("scale_effect", sa.Float(), nullable=True),
        sa.Column("mix_effect", sa.Float(), nullable=True),
        sa.Column("total_change", sa.Float(), nullable=True),
        sa.Column("contribution_pct", sa.Float(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_france_macro_decomp_sector", "france_macro_decomp", ["sector"])

    # Computed results table
    op.create_table(
        "computed_results",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("result_type", sa.String(50), nullable=False),
        sa.Column("sector", sa.String(50), nullable=True),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column(
            "computed_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("is_valid", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("computation_run_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["computation_run_id"], ["computation_runs.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("result_type", "sector", name="uq_result_type_sector"),
    )
    op.create_index(
        "ix_computed_results_result_type", "computed_results", ["result_type"]
    )
    op.create_index("ix_computed_results_sector", "computed_results", ["sector"])
    op.create_index("ix_computed_results_is_valid", "computed_results", ["is_valid"])


def downgrade() -> None:
    op.drop_table("computed_results")
    op.drop_table("france_macro_decomp")
    op.drop_table("employment_data")
    op.drop_table("workforce_transitions")
    op.drop_table("certifications")
    op.drop_table("emerging_tasks")
    op.drop_table("computation_runs")
    op.drop_table("technology_trends")
    op.drop_table("occupations")
    op.drop_table("industries")
