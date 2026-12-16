"""add student assignments and submissions

Revision ID: 2c7f4a91b6d0
Revises: f7b3a2c15d90
Create Date: 2026-12-16
"""
from alembic import op
import sqlalchemy as sa

revision = "2c7f4a91b6d0"
down_revision = "f7b3a2c15d90"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "student_assignments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("teaching_assignment_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("max_marks", sa.Integer(), nullable=True),
        sa.Column("is_published", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.ForeignKeyConstraint(["teaching_assignment_id"], ["teaching_assignments.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("student_assignments") as batch_op:
        batch_op.create_index("ix_student_assignments_teaching_assignment_id", ["teaching_assignment_id"])
        batch_op.create_index("ix_student_assignments_is_published", ["is_published"])

    op.create_table(
        "assignment_submissions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("assignment_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("stored_filename", sa.String(length=80), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["assignment_id"], ["student_assignments.id"]),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("assignment_id", "student_id", name="uq_assignment_student_submission"),
        sa.UniqueConstraint("stored_filename"),
    )
    with op.batch_alter_table("assignment_submissions") as batch_op:
        batch_op.create_index("ix_assignment_submissions_assignment_id", ["assignment_id"])
        batch_op.create_index("ix_assignment_submissions_student_id", ["student_id"])


def downgrade():
    op.drop_table("assignment_submissions")
    op.drop_table("student_assignments")
