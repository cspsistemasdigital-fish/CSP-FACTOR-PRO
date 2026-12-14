"""Add cash entries (Receitas/Despesas).

Revision ID: 3f8a6c1d9e74
Revises: 9c2f4a7b1d30
"""
from alembic import op
import sqlalchemy as sa


revision = "3f8a6c1d9e74"
down_revision = "9c2f4a7b1d30"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "cash_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("description", sa.String(length=180), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=True),
        sa.Column("amount", sa.Numeric(15, 2), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("payment_method", sa.String(length=40), nullable=True),
        sa.Column("status", sa.String(length=12), nullable=False, server_default="PAGO"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("updated_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
    )
    op.create_index("ix_cash_entries_code", "cash_entries", ["code"], unique=True)
    op.create_index("ix_cash_entries_kind", "cash_entries", ["kind"])
    op.create_index("ix_cash_entries_description", "cash_entries", ["description"])
    op.create_index("ix_cash_entries_category", "cash_entries", ["category"])
    op.create_index("ix_cash_entries_entry_date", "cash_entries", ["entry_date"])
    op.create_index("ix_cash_entries_status", "cash_entries", ["status"])
    op.create_index("ix_cash_entries_client_id", "cash_entries", ["client_id"])
    op.create_index("ix_cash_entries_is_deleted", "cash_entries", ["is_deleted"])
    op.create_index("ix_cash_entries_kind_date", "cash_entries", ["kind", "entry_date"])
    op.create_index("ix_cash_entries_status_date", "cash_entries", ["status", "entry_date"])


def downgrade():
    op.drop_table("cash_entries")
