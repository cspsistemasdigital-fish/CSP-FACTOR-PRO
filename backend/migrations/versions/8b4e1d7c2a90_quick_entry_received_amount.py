"""Store the net amount delivered to the client in quick entries.

Revision ID: 8b4e1d7c2a90
Revises: 7d3a2b1c9e40
"""
from alembic import op
import sqlalchemy as sa


revision = "8b4e1d7c2a90"
down_revision = "7d3a2b1c9e40"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "quick_entries",
        sa.Column("received_amount", sa.Numeric(15, 2), nullable=True),
    )


def downgrade():
    op.drop_column("quick_entries", "received_amount")
