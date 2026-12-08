from datetime import date, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import AttendanceRecord, AttendanceSession, Student, TeachingAssignment
from app.models.user import User
from app.services.authorization import roles_required

attendance_bp = Blueprint("attendance", __name__, url_prefix="/attendance")

STATUSES = ("PRESENT", "ABSENT", "OD")
PERIODS = range(1, 9)
MAX_BACKDATE_DAYS = 7


def own_assignment_or_404(assignment_id):
    assignment = db.session.get(TeachingAssignment, assignment_id)
    if (
        assignment is None
        or not assignment.is_active
        or assignment.lecturer_id != current_user.id
    ):
        abort(404)
    return assignment


def date_error(session_date):
    today = date.today()
    if session_date > today:
        return "You cannot mark attendance for a future date."
    if session_date < today - timedelta(days=MAX_BACKDATE_DAYS):
        return f"Attendance can only be edited within {MAX_BACKDATE_DAYS} days."
    return None


@attendance_bp.route("/")
@roles_required("LECTURER", "CLASS_TEACHER")
def my_classes():
    assignments = (
        TeachingAssignment.query.filter_by(lecturer_id=current_user.id, is_active=True)
        .order_by(TeachingAssignment.class_group_id, TeachingAssignment.subject_id)
        .all()
    )
    return render_template("attendance/my_classes.html", assignments=assignments)


@attendance_bp.route("/mark/<int:assignment_id>", methods=["GET", "POST"])
@roles_required("LECTURER", "CLASS_TEACHER")
def mark(assignment_id):
    assignment = own_assignment_or_404(assignment_id)
    source = request.form if request.method == "POST" else request.args

    raw_date = source.get("date") or date.today().isoformat()
    try:
        session_date = date.fromisoformat(raw_date)
    except ValueError:
        session_date = None
    period = source.get("period", default=1, type=int)

    error = None
    if session_date is None:
        error = "Enter a valid date."
    elif period not in PERIODS:
        error = "Period must be between 1 and 8."
    else:
        error = date_error(session_date)

    if error:
        flash(error, "danger")
        if request.method == "POST":
            return redirect(url_for("attendance.mark", assignment_id=assignment.id))
        session_date, period = date.today(), 1

    students = (
        Student.query.join(User, Student.user_id == User.id)
        .filter(
            Student.class_group_id == assignment.class_group_id,
            User.status == "ACTIVE",
        )
        .order_by(Student.register_no)
        .all()
    )

    existing = AttendanceSession.query.filter_by(
        assignment_id=assignment.id, session_date=session_date, period=period
    ).first()

    if request.method == "POST":
        chosen = {}
        for s in students:
            value = request.form.get(f"status_{s.id}")
            if value not in STATUSES:
                flash("Mark every student before saving.", "danger")
                return redirect(
                    url_for(
                        "attendance.mark",
                        assignment_id=assignment.id,
                        date=session_date.isoformat(),
                        period=period,
                    )
                )
            chosen[s.id] = value

        if not students:
            flash("This class has no active students.", "danger")
        else:
            record_session = existing
            if record_session is None:
                record_session = AttendanceSession(
                    assignment_id=assignment.id,
                    session_date=session_date,
                    period=period,
                    created_by=current_user.id,
                )
                db.session.add(record_session)
                db.session.flush()

            old = {r.student_id: r for r in record_session.records}
            for s in students:
                record = old.get(s.id)
                if record:
                    record.status = chosen[s.id]
                else:
                    db.session.add(
                        AttendanceRecord(
                            session_id=record_session.id,
                            student_id=s.id,
                            status=chosen[s.id],
                        )
                    )
            try:
                db.session.commit()
                absent = sum(1 for v in chosen.values() if v == "ABSENT")
                flash(f"Attendance saved. {absent} absent of {len(students)}.", "success")
            except IntegrityError:
                db.session.rollback()
                flash("Could not save attendance. Please try again.", "danger")

            return redirect(
                url_for(
                    "attendance.mark",
                    assignment_id=assignment.id,
                    date=session_date.isoformat(),
                    period=period,
                )
            )

    current = {r.student_id: r.status for r in existing.records} if existing else {}
    today = date.today()
    return render_template(
        "attendance/mark.html",
        assignment=assignment,
        students=students,
        current=current,
        session_date=session_date.isoformat(),
        period=period,
        periods=PERIODS,
        today=today.isoformat(),
        min_date=(today - timedelta(days=MAX_BACKDATE_DAYS)).isoformat(),
        already_marked=existing is not None,
    )