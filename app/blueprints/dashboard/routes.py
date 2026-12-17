
from datetime import date, timedelta

from flask import Blueprint, abort, render_template, g
from flask_login import current_user, login_required
from sqlalchemy import or_
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from app.extensions import db
from app.models import AssignmentSubmission, StudentAssignment
from app.models import Assessment, AttendanceSession, Student, TeachingAssignment, User
from app.services import schedule_service, announcement_service, attendance_service, calculations, preference_service

dashboard_bp = Blueprint("dashboard", __name__)

ROLE_TEMPLATES = {
    "PRINCIPAL": "dashboard/principal.html",
    "HOD": "dashboard/hod.html",
    "CLASS_TEACHER": "dashboard/teacher.html",
    "LECTURER": "dashboard/lecturer.html",
    "STUDENT": "dashboard/student.html",
}


def announcement_context(limit=3):
    items = announcement_service.visible_announcements(current_user).limit(limit).all()
    fresh = announcement_service.unread_ids(current_user) & {a.id for a in items}
    announcement_service.mark_read(current_user, fresh)
    return {"ann_items": items, "ann_fresh": fresh}


def teaching_context():
    assignments = (
        TeachingAssignment.query.filter_by(
            lecturer_id=current_user.id, is_active=True
        )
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


def student_context():
    student = Student.query.filter_by(user_id=current_user.id).first()
    if student is None:
        return {"student": None}

    overall = attendance_service.overall_attendance(student)
    results = calculations.student_results(student)

    if overall["status"] == "LOW" or results["arrears"]:
        standing = ("HIGH", "Needs attention")
    elif overall["status"] == "WARN":
        standing = ("MEDIUM", "At risk")
    elif overall["status"] == "NONE" and results["cgpa"] is None:
        standing = ("NONE", "No data yet")
    else:
        standing = ("OK", "On track")

    weakest = None
    subjects = [
        r for r in attendance_service.subject_attendance(student)
        if r["pct"] is not None
    ]
    if subjects:
        weakest = min(subjects, key=lambda r: r["pct"])

    return {
        "student": student,
        "overall": overall,
        "results": results,
        "standing": standing,
        "weakest": weakest,
        "threshold": attendance_service.THRESHOLD,
    }


def principal_context():
    return {
        "college": getattr(g, "college", {}),
        "total_students": Student.query.count(),
        "total_staff": User.query.filter(
            User.role.in_(["HOD", "CLASS_TEACHER", "LECTURER"]),
            User.status == "ACTIVE"
        ).count(),
        "total_hods": User.query.filter_by(role="HOD", status="ACTIVE").count(),
        "total_teachers": User.query.filter(
            User.role.in_(["CLASS_TEACHER", "LECTURER"]),
            User.status == "ACTIVE"
        ).count(),
        "total_assessments": Assessment.query.filter_by(is_active=True).count(),
    }


def pending_work(student, limit):
    """Published, not yet submitted, not past the due date."""
    return (
        StudentAssignment.query.join(TeachingAssignment)
        .filter(
            TeachingAssignment.class_group_id == student.class_group_id,
            TeachingAssignment.is_active.is_(True),
            StudentAssignment.is_published.is_(True),
            or_(StudentAssignment.due_date.is_(None), StudentAssignment.due_date >= date.today()),
            ~StudentAssignment.submissions.any(AssignmentSubmission.student_id == student.id),
        )
        .order_by(StudentAssignment.due_date.is_(None), StudentAssignment.due_date)
        .limit(limit)
        .all()
    )


@dashboard_bp.route("/")
@login_required
def home():
    template = ROLE_TEMPLATES.get(current_user.role)
    if template is None:
        abort(403)

    context = {}

    if current_user.role == "PRINCIPAL":
        context = principal_context()
    elif current_user.role in ("LECTURER", "CLASS_TEACHER"):
        context = teaching_context()
    elif current_user.role == "STUDENT":
        context = student_context()

    if current_user.role in preference_service.WIDGETS:
        order, hidden = preference_service.get_layout(current_user)
        context["widgets"] = [k for k in order if k not in hidden]

    counts = preference_service.get_counts(current_user)
    if "upcoming" in counts:
        rows = schedule_service.visible_events(current_user).limit(counts["upcoming"]).all()
        context["upcoming_list"] = rows
        if "goals" in counts:
            context["goals_limit"] = counts["goals"]
    if counts.get("classes"):
        context["assignments"] = context["assignments"][:counts["classes"]]
    if "assignments" in counts and context.get("student"):
        context["pending_work"] = pending_work(context["student"], counts["assignments"])

    # Don't mark announcements as read if the student has hidden them
    show_news = "announcements" in context.get("widgets", ["announcements"])
    if current_user.role != "PRINCIPAL" and show_news:
        context.update(announcement_context(counts.get("announcements", 3)))

    return render_template(template, **context)


@dashboard_bp.route("/customize", methods=["GET", "POST"])
@login_required
def customize():
    labels = preference_service.WIDGETS.get(current_user.role)
    if labels is None:
        abort(403)

    if request.method == "POST":
        if request.form.get("reset"):
            preference_service.save_layout(current_user, list(labels), {})
        else:
            positions = {k: request.form.get(f"pos_{k}", type=int) for k in labels}
            chosen = {k: request.form.get(f"count_{k}", type=int) for k in preference_service.COUNTS}
            preference_service.save_layout(
                current_user, request.form.getlist("show"), positions, chosen
            )
        flash("Dashboard updated.", "success")
        return redirect(url_for("dashboard.home"))

    order, hidden = preference_service.get_layout(current_user)
    return render_template(
        "dashboard/customize.html", labels=labels, order=order, hidden=hidden,
        counts=preference_service.get_counts(current_user),
        choices=preference_service.COUNTS,
    )
