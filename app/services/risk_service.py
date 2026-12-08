from sqlalchemy import func

from app.extensions import db
from app.models import Assessment, Mark, Student, TeachingAssignment
from app.models.user import User
from app.services import attendance_service

# Placeholder thresholds: confirm the real rules with your HOD.
MARKS_LOW_BELOW = 40
MARKS_WARN_BELOW = 50


def class_marks_average(class_group_id):
    """Average percentage across a student's entered marks (absent ones ignored)."""
    rows = (
        db.session.query(
            Mark.student_id,
            func.avg(Mark.marks_obtained * 100.0 / Assessment.max_marks),
        )
        .join(Assessment, Mark.assessment_id == Assessment.id)
        .join(TeachingAssignment, Assessment.assignment_id == TeachingAssignment.id)
        .filter(
            TeachingAssignment.class_group_id == class_group_id,
            Assessment.is_active.is_(True),
            Mark.is_absent.is_(False),
            Mark.marks_obtained.isnot(None),
        )
        .group_by(Mark.student_id)
        .all()
    )
    return {student_id: round(float(avg), 1) for student_id, avg in rows}


def _marks_status(avg):
    if avg is None:
        return "NONE"
    if avg < MARKS_LOW_BELOW:
        return "LOW"
    if avg < MARKS_WARN_BELOW:
        return "WARN"
    return "OK"


def class_risk(class_group_id):
    """One row per active student, highest risk first."""
    attendance = attendance_service.class_attendance(class_group_id)
    averages = class_marks_average(class_group_id)
    students = (
        Student.query.join(User, Student.user_id == User.id)
        .filter(Student.class_group_id == class_group_id, User.status == "ACTIVE")
        .order_by(Student.register_no)
        .all()
    )

    rows = []
    for s in students:
        att = attendance.get(s.id)
        att_pct = att["pct"] if att else None
        att_status = att["status"] if att else "NONE"
        avg = averages.get(s.id)
        marks_status = _marks_status(avg)

        reasons = []
        if att_status in ("LOW", "WARN"):
            reasons.append(f"Attendance {att_pct}%")
        if marks_status in ("LOW", "WARN"):
            reasons.append(f"Marks average {avg}%")

        statuses = (att_status, marks_status)
        if "LOW" in statuses:
            level = "HIGH"
        elif "WARN" in statuses:
            level = "MEDIUM"
        else:
            level = "OK"

        rows.append(
            {
                "student": s,
                "attendance_pct": att_pct,
                "marks_avg": avg,
                "level": level,
                "reasons": reasons,
            }
        )

    order = {"HIGH": 0, "MEDIUM": 1, "OK": 2}
    rows.sort(key=lambda r: (order[r["level"]], r["student"].register_no))
    return rows