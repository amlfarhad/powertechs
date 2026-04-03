"""Add certification and transition metadata

Revision ID: 002_cert_meta
Revises: 001_initial
Create Date: 2026-04-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "002_cert_meta"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("certifications", sa.Column("cost_label", sa.Text(), nullable=True))
    op.add_column("certifications", sa.Column("duration_label", sa.Text(), nullable=True))
    op.add_column("certifications", sa.Column("fast_track", sa.String(length=50), nullable=True))
    op.add_column("certifications", sa.Column("description", sa.Text(), nullable=True))

    op.add_column("workforce_transitions", sa.Column("fit_pct", sa.Integer(), nullable=True))
    op.add_column("workforce_transitions", sa.Column("certs_needed", sa.Integer(), nullable=True))
    op.add_column("workforce_transitions", sa.Column("certs_held", sa.JSON(), nullable=True))
    op.add_column("workforce_transitions", sa.Column("certs_required", sa.JSON(), nullable=True))
    op.add_column("workforce_transitions", sa.Column("timeline_label", sa.String(length=50), nullable=True))
    op.add_column("workforce_transitions", sa.Column("cost_label", sa.Text(), nullable=True))
    op.add_column("workforce_transitions", sa.Column("fast_track", sa.String(length=50), nullable=True))


def downgrade() -> None:
    op.drop_column("workforce_transitions", "fast_track")
    op.drop_column("workforce_transitions", "cost_label")
    op.drop_column("workforce_transitions", "timeline_label")
    op.drop_column("workforce_transitions", "certs_required")
    op.drop_column("workforce_transitions", "certs_held")
    op.drop_column("workforce_transitions", "certs_needed")
    op.drop_column("workforce_transitions", "fit_pct")

    op.drop_column("certifications", "description")
    op.drop_column("certifications", "fast_track")
    op.drop_column("certifications", "duration_label")
    op.drop_column("certifications", "cost_label")
