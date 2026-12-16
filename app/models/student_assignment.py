from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class StudentAssignment(db.Model):
    """A published piece of work for students in one teaching class."""

    __tablename__ = "student_assignments"

    id = db.Column(db.Integer, primary_key=True)
    teaching_assignment_id = db.Column(
        db.Integer, db.ForeignKey("teaching_assignments.id"), nullable=False, index=True
    )
    title = db.Column(db.String(120), nullable=False)
    instructions = db.Column(db.Text, nullable=False)
    due_date = db.Column(db.Date, nullable=True)
    max_marks = db.Column(db.Integer, nullable=True)
    is_published = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    teaching_assignment = db.relationship("TeachingAssignment")
    creator = db.relationship("User", foreign_keys=[created_by])
    submissions = db.relationship(
        "AssignmentSubmission", back_populates="assignment", cascade="all, delete-orphan"
    )


class AssignmentSubmission(db.Model):
    """One current submission per student and published assignment."""

    __tablename__ = "assignment_submissions"
    __table_args__ = (
        db.UniqueConstraint("assignment_id", "student_id", name="uq_assignment_student_submission"),
    )

    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(
        db.Integer, db.ForeignKey("student_assignments.id"), nullable=False, index=True
    )
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False, index=True)
    answer_text = db.Column(db.Text, nullable=True)
    original_filename = db.Column(db.String(255), nullable=True)
    stored_filename = db.Column(db.String(80), nullable=True, unique=True)
    submitted_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    marks_awarded = db.Column(db.Integer, nullable=True)
    feedback = db.Column(db.Text, nullable=True)
    graded_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    graded_at = db.Column(db.DateTime(timezone=True), nullable=True)

    assignment = db.relationship("StudentAssignment", back_populates="submissions")
    student = db.relationship("Student")
    grader = db.relationship("User", foreign_keys=[graded_by])
