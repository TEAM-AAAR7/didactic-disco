import re

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import ClassGroup, Department, Subject
from app.models.user import User
from app.services.authorization import roles_required

academic_bp = Blueprint("academic", __name__, url_prefix="/academic")

BATCH_RE = re.compile(r"^\d{4}-\d{4}$")
SUBJECT_CODE_RE = re.compile(r"^[A-Z0-9-]{2,15}$")


# ---------- Classes ----------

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


# ---------- Subjects ----------

@academic_bp.route("/subjects")
@roles_required("HOD")
def subjects():
    all_subjects = Subject.query.order_by(Subject.semester, Subject.code).all()
    return render_template("academic/subjects.html", subjects=all_subjects)


@academic_bp.route("/subjects/new", methods=["GET", "POST"])
@roles_required("HOD")
def new_subject():
    departments = Department.query.filter_by(is_active=True).all()

    if request.method == "POST":
        department_id = request.form.get("department_id", type=int)
        code = request.form.get("code", "").strip().upper()
        name = request.form.get("name", "").strip()
        semester = request.form.get("semester", type=int)
        credits = request.form.get("credits", type=int)

        error = None
        if not any(d.id == department_id for d in departments):
            error = "Choose a valid department."
        elif not SUBJECT_CODE_RE.match(code):
            error = "Code must be 2-15 letters, digits or hyphens (e.g. IT501)."
        elif not 2 <= len(name) <= 120:
            error = "Subject name must be 2-120 characters."
        elif semester is None or not 1 <= semester <= 6:
            error = "Semester must be between 1 and 6."
        elif credits is None or not 1 <= credits <= 6:
            error = "Credits must be between 1 and 6."

        if error:
            flash(error, "danger")
        else:
            db.session.add(
                Subject(
                    department_id=department_id,
                    code=code,
                    name=name,
                    semester=semester,
                    credits=credits,
                )
            )
            try:
                db.session.commit()
                flash("Subject created.", "success")
                return redirect(url_for("academic.subjects"))
            except IntegrityError:
                db.session.rollback()
                flash("That subject code already exists.", "danger")

    return render_template("academic/subject_form.html", departments=departments)


@academic_bp.route("/subjects/<int:subject_id>/toggle", methods=["POST"])
@roles_required("HOD")
def toggle_subject(subject_id):
    subject = db.session.get(Subject, subject_id)
    if subject is None:
        abort(404)
    subject.is_active = not subject.is_active
    db.session.commit()
    flash(f"{subject.code} {'activated' if subject.is_active else 'deactivated'}.", "success")
    return redirect(url_for("academic.subjects"))