from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


CATEGORIES = ("UNIT_TEST", "ASSIGNMENT", "INTERNAL", "MODEL_EXAM")


class Assessment(db.Model):
    __tablename__ = "assessments"
    __table_args__ = (
        db.UniqueConstraint("assignment_id", "name", name="uq_assessment_name"),
    )

    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(
        db.Integer, db.ForeignKey("teaching_assignments.id"), nullable=False, index=True
    )
    name = db.Column(db.String(60), nullable=False)
    category = db.Column(db.String(20), nullable=False)
    max_marks = db.Column(db.Integer, nullable=False)
    assessment_date = db.Column(db.Date, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    assignment = db.relationship("TeachingAssignment")
    marks = db.relationship("Mark", back_populates="assessment")


class Mark(db.Model):
    __tablename__ = "marks"
    __table_args__ = (
        db.UniqueConstraint("assessment_id", "student_id", name="uq_mark"),
    )

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(
        db.Integer, db.ForeignKey("assessments.id"), nullable=False
    )
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id"), nullable=False, index=True
    )
    marks_obtained = db.Column(db.Float, nullable=True)  # None when absent
    is_absent = db.Column(db.Boolean, nullable=False, default=False)
    entered_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    assessment = db.relationship("Assessment", back_populates="marks")
    student = db.relationship("Student")