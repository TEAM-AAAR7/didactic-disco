from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class AttendanceSession(db.Model):
    __tablename__ = "attendance_sessions"
    __table_args__ = (
        db.UniqueConstraint(
            "assignment_id", "session_date", "period", name="uq_attendance_session"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(
        db.Integer, db.ForeignKey("teaching_assignments.id"), nullable=False
    )
    session_date = db.Column(db.Date, nullable=False, index=True)
    period = db.Column(db.Integer, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    assignment = db.relationship("TeachingAssignment")
    records = db.relationship("AttendanceRecord", back_populates="attendance_session")


class AttendanceRecord(db.Model):
    __tablename__ = "attendance_records"
    __table_args__ = (
        db.UniqueConstraint("session_id", "student_id", name="uq_attendance_record"),
    )

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(
        db.Integer, db.ForeignKey("attendance_sessions.id"), nullable=False
    )
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id"), nullable=False, index=True
    )
    status = db.Column(db.String(10), nullable=False)
    marked_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    attendance_session = db.relationship("AttendanceSession", back_populates="records")
    student = db.relationship("Student")