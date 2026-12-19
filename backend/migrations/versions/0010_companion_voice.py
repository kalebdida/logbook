"""how the companion talks to its owner: sweet (default) or brutal

Revision ID: 0010
Revises: 0009
"""
from alembic import op
import sqlalchemy as sa


revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("profiles", sa.Column("voice", sa.String(12), nullable=False, server_default="sweet"))


def downgrade() -> None:
    op.drop_column("profiles", "voice")
