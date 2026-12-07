"""Add provisional quick entries.

Revision ID: 7d3a2b1c9e40
Revises: 4e6f8a1b2c3d
"""
from alembic import op
import sqlalchemy as sa


revision = "7d3a2b1c9e40"
down_revision = "4e6f8a1b2c3d"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "quick_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("kind", sa.String(length=12), nullable=False),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id"), nullable=True),
        sa.Column("client_name", sa.String(length=180), nullable=False),
        sa.Column("amount", sa.Numeric(15, 2), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("completed_entity_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("updated_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
    )
    op.create_index("ix_quick_entries_code", "quick_entries", ["code"], unique=True)
    op.create_index("ix_quick_entries_kind", "quick_entries", ["kind"])
    op.create_index("ix_quick_entries_client_id", "quick_entries", ["client_id"])
    op.create_index("ix_quick_entries_client_name", "quick_entries", ["client_name"])
    op.create_index("ix_quick_entries_entry_date", "quick_entries", ["entry_date"])
    op.create_index("ix_quick_entries_completed", "quick_entries", ["completed"])
    op.create_index("ix_quick_entries_is_deleted", "quick_entries", ["is_deleted"])


def downgrade():
    op.drop_table("quick_entries")
