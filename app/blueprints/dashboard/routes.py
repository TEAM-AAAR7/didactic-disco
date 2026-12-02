from flask import Blueprint, render_template, abort
from flask_login import login_required, current_user

dashboard_bp = Blueprint("dashboard", __name__)

ROLE_TEMPLATES = {
    "HOD": "dashboard/hod.html",
    "CLASS_TEACHER": "dashboard/teacher.html",
    "LECTURER": "dashboard/lecturer.html",
    "STUDENT": "dashboard/student.html",
}


@dashboard_bp.route("/")
@login_required
def home():
    template = ROLE_TEMPLATES.get(current_user.role)
    if template is None:
        abort(403)
    return render_template(template)