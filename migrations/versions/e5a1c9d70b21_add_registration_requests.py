"""add registration requests

Revision ID: e5a1c9d70b21
Revises: aeda410e2ca2
"""
from alembic import op
import sqlalchemy as sa

revision = "e5a1c9d70b21"
down_revision = "aeda410e2ca2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "registration_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("register_no", sa.String(20), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(120), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("class_group_id", sa.Integer(), sa.ForeignKey("class_groups.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade():
    op.drop_table("registration_requests")
