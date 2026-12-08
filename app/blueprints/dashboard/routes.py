from datetime import date, timedelta

from flask import Blueprint, abort, render_template
from flask_login import current_user, login_required

from app.models import Assessment, AttendanceSession, TeachingAssignment

dashboard_bp = Blueprint("dashboard", __name__)

ROLE_TEMPLATES = {
    "HOD": "dashboard/hod.html",
    "CLASS_TEACHER": "dashboard/teacher.html",
    "LECTURER": "dashboard/lecturer.html",
    "STUDENT": "dashboard/student.html",
}


def teaching_context():
    assignments = (
        TeachingAssignment.query.filter_by(lecturer_id=current_user.id, is_active=True)
        .order_by(TeachingAssignment.class_group_id, TeachingAssignment.subject_id)
        .all()
    )
    ids = [a.id for a in assignments]
    assessments = sessions_week = 0
    if ids:
        assessments = Assessment.query.filter(
            Assessment.assignment_id.in_(ids), Assessment.is_active.is_(True)
        ).count()
        sessions_week = AttendanceSession.query.filter(
            AttendanceSession.assignment_id.in_(ids),
            AttendanceSession.session_date >= date.today() - timedelta(days=7),
        ).count()
    return {
        "assignments": assignments,
        "t_stats": {
            "classes": len(assignments),
            "assessments": assessments,
            "sessions_week": sessions_week,
        },
    }


@dashboard_bp.route("/")
@login_required
def home():
    template = ROLE_TEMPLATES.get(current_user.role)
    if template is None:
        abort(403)
    context = {}
    if current_user.role in ("LECTURER", "CLASS_TEACHER"):
        context = teaching_context()
    return render_template(template, **context)