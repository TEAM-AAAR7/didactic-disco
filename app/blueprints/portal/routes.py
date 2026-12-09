from flask import Blueprint, abort, render_template
from flask_login import current_user
from app.services import attendance_service, calculations, marks_service
from app.models import Student
from app.services import attendance_service, marks_service
from app.services.authorization import roles_required

portal_bp = Blueprint("portal", __name__, url_prefix="/me")


def current_student():
    return Student.query.filter_by(user_id=current_user.id).first()


@portal_bp.app_context_processor
def portal_helpers():
    def my_attendance_summary():
        if not current_user.is_authenticated:
            return None
        student = current_student()
        if student is None:
            return None
        return attendance_service.overall_attendance(student)

    return {"my_attendance_summary": my_attendance_summary}


@portal_bp.route("/attendance")
@roles_required("STUDENT")
def attendance():
    student = current_student()
    if student is None:
        abort(404)
    return render_template(
        "portal/attendance.html",
        overall=attendance_service.overall_attendance(student),
        subjects=attendance_service.subject_attendance(student),
        threshold=attendance_service.THRESHOLD,
    )

@portal_bp.route("/marks")
@roles_required("STUDENT")
def marks():
    student = current_student()
    if student is None:
        abort(404)
    return render_template(
        "portal/marks.html", groups=marks_service.student_marks(student)
    )

@portal_bp.route("/results")
@roles_required("STUDENT")
def results():
    student = current_student()
    if student is None:
        abort(404)
    return render_template(
        "portal/results.html", res=calculations.student_results(student)
    )