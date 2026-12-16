"""add personal archive tables

Revision ID: f7b3a2c15d90
Revises: e5a1c9d70b21
"""
from alembic import op

from app.extensions import db

revision = "f7b3a2c15d90"
down_revision = "e5a1c9d70b21"
branch_labels = None
depends_on = None

TABLES = ("direct_conversation_preferences", "personal_announcement_archives")


def upgrade():
    # checkfirst: some laptops already created these tables by hand.
    for name in TABLES:
        db.metadata.tables[name].create(op.get_bind(), checkfirst=True)


def downgrade():
    for name in TABLES:
        db.metadata.tables[name].drop(op.get_bind(), checkfirst=True)
