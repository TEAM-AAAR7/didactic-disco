import re

from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import ClassGroup, Department
from app.models.user import User
from app.services.authorization import roles_required

academic_bp = Blueprint("academic", __name__, url_prefix="/academic")

BATCH_RE = re.compile(r"^\d{4}-\d{4}$")


@academic_bp.route("/classes")
@roles_required("HOD")
def classes():
    all_classes = ClassGroup.query.order_by(
        ClassGroup.batch.desc(), ClassGroup.semester, ClassGroup.section
    ).all()
    return render_template("academic/classes.html", classes=all_classes)


@academic_bp.route("/classes/new", methods=["GET", "POST"])
@roles_required("HOD")
def new_class():
    departments = Department.query.filter_by(is_active=True).all()
    teachers = User.query.filter_by(role="CLASS_TEACHER", status="ACTIVE").all()

    if request.method == "POST":
        department_id = request.form.get("department_id", type=int)
        batch = request.form.get("batch", "").strip()
        semester = request.form.get("semester", type=int)
        section = request.form.get("section", "").strip().upper()
        teacher_id = request.form.get("class_teacher_id", type=int)

        error = None
        if not any(d.id == department_id for d in departments):
            error = "Choose a valid department."
        elif not BATCH_RE.match(batch):
            error = "Batch must look like 2023-2026."
        elif semester is None or not 1 <= semester <= 6:
            error = "Semester must be between 1 and 6."
        elif not section.isalnum() or len(section) > 5:
            error = "Section must be 1-5 letters or digits."
        elif teacher_id and not any(t.id == teacher_id for t in teachers):
            error = "Choose a valid class teacher."

        if error:
            flash(error, "danger")
        else:
            db.session.add(
                ClassGroup(
                    department_id=department_id,
                    batch=batch,
                    semester=semester,
                    section=section,
                    class_teacher_id=teacher_id or None,
                )
            )
            try:
                db.session.commit()
                flash("Class created.", "success")
                return redirect(url_for("academic.classes"))
            except IntegrityError:
                db.session.rollback()
                flash("That class already exists.", "danger")

    return render_template(
        "academic/class_form.html", departments=departments, teachers=teachers
    )