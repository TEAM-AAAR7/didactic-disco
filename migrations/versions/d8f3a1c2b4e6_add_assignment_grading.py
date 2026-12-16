"""add assignment grading fields

Revision ID: d8f3a1c2b4e6
Revises: c3a9d4e1f2b7
Create Date: 2026-12-16
"""
from alembic import op
import sqlalchemy as sa

revision = "d8f3a1c2b4e6"
down_revision = "c3a9d4e1f2b7"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("assignment_submissions") as batch_op:
        batch_op.add_column(sa.Column("marks_awarded", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("feedback", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("graded_by", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("graded_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_foreign_key(
            "fk_assignment_submissions_graded_by_users",
            "users", ["graded_by"], ["id"],
        )


def downgrade():
    with op.batch_alter_table("assignment_submissions") as batch_op:
        batch_op.drop_constraint("fk_assignment_submissions_graded_by_users", type_="foreignkey")
        batch_op.drop_column("graded_at")
        batch_op.drop_column("graded_by")
        batch_op.drop_column("feedback")
        batch_op.drop_column("marks_awarded")