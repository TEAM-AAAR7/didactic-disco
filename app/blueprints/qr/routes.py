from datetime import date

from flask import (
    Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for,
)
from flask_login import current_user, login_required

from app.extensions import db
from app.models import QrWindow, Student, TeachingAssignment
from app.services import qr_service
from app.services.authorization import roles_required

qr_bp = Blueprint("qr", __name__, url_prefix="/attendance/qr")

STAFF = ("LECTURER", "CLASS_TEACHER")
PERIODS = range(1, 9)
DURATIONS = (5, 10, 15)


def own_assignment_or_404(assignment_id):
    assignment = db.session.get(TeachingAssignment, assignment_id)
    if (
        assignment is None
        or not assignment.is_active
        or assignment.lecturer_id != current_user.id
    ):
        abort(404)
    return assignment


def own_window_or_404(window_id):
    window = db.session.get(QrWindow, window_id)
    if (
        window is None
        or window.attendance_session.assignment.lecturer_id != current_user.id
    ):
        abort(404)
    return window


@qr_bp.route("/start/<int:assignment_id>", methods=["GET", "POST"])
@roles_required(*STAFF)
def start(assignment_id):
    assignment = own_assignment_or_404(assignment_id)
    if request.method == "POST":
        period = request.form.get("period", type=int)
        minutes = request.form.get("minutes", type=int)
        if period not in PERIODS or minutes not in DURATIONS:
            flash("Choose a valid period and duration.", "danger")
        else:
            window = qr_service.open_window(assignment, period, minutes, current_user)
            return redirect(url_for("qr.show", window_id=window.id))
    return render_template(
        "qr/start.html",
        assignment=assignment,
        periods=PERIODS,
        durations=DURATIONS,
        today=date.today(),
    )


@qr_bp.route("/<int:window_id>")
@roles_required(*STAFF)
def show(window_id):
    window = own_window_or_404(window_id)
    qr_service.close_if_expired(window)
    return render_template(
        "qr/show.html", window=window, assignment=window.attendance_session.assignment
    )


@qr_bp.route("/<int:window_id>/token", methods=["POST"])
@roles_required(*STAFF)
def token(window_id):
    window = own_window_or_404(window_id)
    qr_service.close_if_expired(window)
    scanned, total = qr_service.counts(window)
    if not window.is_open:
        return jsonify(closed=True, scanned=scanned, total=total)

    import segno  # imported here so the app still starts if it is not installed

    raw, ttl = qr_service.issue_token(window)
    scan_url = url_for("qr.scan", token=raw, _external=True)
    svg = segno.make(scan_url, error="m").svg_inline(
               omitsize=True, border=2, dark="#000000", light="#ffffff"
    )
    return jsonify(closed=False, svg=svg, ttl=ttl, scanned=scanned, total=total)


@qr_bp.route("/<int:window_id>/status")
@roles_required(*STAFF)
def status(window_id):
    window = own_window_or_404(window_id)
    qr_service.close_if_expired(window)
    scanned, total = qr_service.counts(window)
    return jsonify(
        closed=not window.is_open,
        scanned=scanned,
        total=total,
        seconds_left=qr_service.seconds_left(window),
    )


@qr_bp.route("/<int:window_id>/close", methods=["POST"])
@roles_required(*STAFF)
def close(window_id):
    window = own_window_or_404(window_id)
    qr_service.close_window(window)
    session = window.attendance_session
    flash(
        "QR attendance closed. Students who did not scan are marked Absent. "
        "Review and change anything below.",
        "success",
    )
    return redirect(
        url_for(
            "attendance.mark",
            assignment_id=session.assignment_id,
            date=session.session_date.isoformat(),
            period=session.period,
        )
    )


@qr_bp.route("/scan/<token>", methods=["GET", "POST"])
@login_required
@roles_required("STUDENT")
def scan(token):
    student = Student.query.filter_by(user_id=current_user.id).first()
    if student is None:
        abort(404)

    window = qr_service.find_valid(token)
    if window is None:
        return (
            render_template(
                "qr/result.html",
                ok=False,
                message="This QR code has expired. Scan the code that is on the screen now.",
            ),
            400,
        )

    assignment = window.attendance_session.assignment
    if assignment.class_group_id != student.class_group_id:
        return (
            render_template(
                "qr/result.html",
                ok=False,
                message="This attendance session is not for your class.",
            ),
            403,
        )

    if request.method == "POST":
        ok, message = qr_service.mark_present(window, student)
        return render_template("qr/result.html", ok=ok, message=message)

    return render_template(
        "qr/confirm.html", window=window, assignment=assignment
    )