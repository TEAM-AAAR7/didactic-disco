from sqlalchemy import case, func

from app.extensions import db
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    Subject,
    TeachingAssignment,
)

COUNTED = ("PRESENT", "OD")   # on-duty counts as attended
THRESHOLD = 75                # minimum percentage required
WARN_BELOW = 75
LOW_BELOW = 65


def _percentage(attended, total):
    if not total:
        return None
    return round(attended * 100 / total, 1)


def _status(pct):
    if pct is None:
        return "NONE"
    if pct >= WARN_BELOW:
        return "OK"
    if pct >= LOW_BELOW:
        return "WARN"
    return "LOW"


def _targets(attended, total):
    """(classes to attend in a row to reach THRESHOLD, classes that can still be missed)."""
    if not total:
        return 0, 0
    need = max(0, -(-(THRESHOLD * total - 100 * attended) // (100 - THRESHOLD)))
    can_miss = max(0, (attended * 100) // THRESHOLD - total)
    return need, can_miss


def _row(label_code, label_name, total, attended):
    pct = _percentage(attended, total)
    need, can_miss = _targets(attended, total)
    return {
        "code": label_code,
        "name": label_name,
        "total": total,
        "attended": attended,
        "pct": pct,
        "status": _status(pct),
        "need": need,
        "can_miss": can_miss,
    }


def subject_attendance(student):
    attended = func.sum(case((AttendanceRecord.status.in_(COUNTED), 1), else_=0))
    rows = (
        db.session.query(
            Subject.code, Subject.name, func.count(AttendanceRecord.id), attended
        )
        .select_from(AttendanceRecord)
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .join(TeachingAssignment, AttendanceSession.assignment_id == TeachingAssignment.id)
        .join(Subject, TeachingAssignment.subject_id == Subject.id)
        .filter(AttendanceRecord.student_id == student.id)
        .group_by(Subject.code, Subject.name)
        .order_by(Subject.code)
        .all()
    )
    return [_row(code, name, total, int(att or 0)) for code, name, total, att in rows]


def overall_attendance(student):
    subjects = subject_attendance(student)
    total = sum(r["total"] for r in subjects)
    attended = sum(r["attended"] for r in subjects)
    return _row("ALL", "Overall", total, attended)


def class_attendance(class_group_id):
    """Overall % for every student who has records in a class (used by reports and risk flags)."""
    attended = func.sum(case((AttendanceRecord.status.in_(COUNTED), 1), else_=0))
    rows = (
        db.session.query(AttendanceRecord.student_id, func.count(AttendanceRecord.id), attended)
        .select_from(AttendanceRecord)
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .join(TeachingAssignment, AttendanceSession.assignment_id == TeachingAssignment.id)
        .filter(TeachingAssignment.class_group_id == class_group_id)
        .group_by(AttendanceRecord.student_id)
        .all()
    )
    return {
        student_id: _row("ALL", "Overall", total, int(att or 0))
        for student_id, total, att in rows
    }