"""add user profile fields

Revision ID: c3a9d4e1f2b7
Revises: 2c7f4a91b6d0
Create Date: 2026-12-16
"""
from alembic import op
import sqlalchemy as sa

revision = "c3a9d4e1f2b7"
down_revision = "2c7f4a91b6d0"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("theme", sa.String(length=10), nullable=False, server_default="light"))
        batch_op.add_column(sa.Column("photo_filename", sa.String(length=120), nullable=True))


def downgrade():
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("photo_filename")
        batch_op.drop_column("theme")