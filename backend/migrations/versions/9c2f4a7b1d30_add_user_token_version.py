"""Add token_version to users for session invalidation.

Revision ID: 9c2f4a7b1d30
Revises: 8b4e1d7c2a90
"""
from alembic import op
import sqlalchemy as sa


revision = "9c2f4a7b1d30"
down_revision = "8b4e1d7c2a90"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
    )
    # Remove server default after backfilling existing rows; the application sets default=0.
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column("token_version", server_default=None)


def downgrade():
    op.drop_column("users", "token_version")
