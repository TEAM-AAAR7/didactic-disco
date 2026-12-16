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


def _class_form_data():
    return (Department.query.filter_by(is_active=True).order_by(Department.name).all(),
            User.query.filter_by(role="CLASS_TEACHER", status="ACTIVE").order_by(User.name).all())


def _validate_class(department_id, batch, semester, section, teacher_id, departments, teachers):
    if not any(d.id == department_id for d in departments): return "Choose a valid department."
    if not BATCH_RE.match(batch): return "Batch must look like 2023-2026."
    if semester is None or not 1 <= semester <= 6: return "Semester must be between 1 and 6."
    if not section.isalnum() or len(section) > 5: return "Section must be 1-5 letters or digits."
    if teacher_id and not any(t.id == teacher_id for t in teachers): return "Choose a valid class teacher."
    return None


@academic_bp.route("/classes")
@roles_required("HOD")
def classes():
    rows = ClassGroup.query.order_by(ClassGroup.batch.desc(), ClassGroup.semester, ClassGroup.section).all()
    return render_template("academic/classes.html", classes=rows)


@academic_bp.route("/classes/new", methods=["GET", "POST"])
@roles_required("HOD")
def new_class():
    departments, teachers = _class_form_data()
    if request.method == "POST":
        department_id = request.form.get("department_id", type=int)
        batch = request.form.get("batch", "").strip()
        semester = request.form.get("semester", type=int)
        section = request.form.get("section", "").strip().upper()
        teacher_id = request.form.get("class_teacher_id", type=int)
        error = _validate_class(department_id, batch, semester, section, teacher_id, departments, teachers)
        if error: flash(error, "danger")
        else:
            db.session.add(ClassGroup(department_id=department_id, batch=batch, semester=semester,
                                      section=section, class_teacher_id=teacher_id or None))
            try:
                db.session.commit(); flash("Class created.", "success"); return redirect(url_for("academic.classes"))
            except IntegrityError:
                db.session.rollback(); flash("That class already exists.", "danger")
    return render_template("academic/class_form.html", departments=departments, teachers=teachers, class_group=None)


@academic_bp.route("/classes/<int:class_id>/edit", methods=["GET", "POST"])
@roles_required("HOD")
def edit_class(class_id):
    row = db.session.get(ClassGroup, class_id)
    if row is None: abort(404)
    departments, teachers = _class_form_data()
    if request.method == "POST":
        department_id = request.form.get("department_id", type=int)
        batch = request.form.get("batch", "").strip()
        semester = request.form.get("semester", type=int)
        section = request.form.get("section", "").strip().upper()
        teacher_id = request.form.get("class_teacher_id", type=int)
        error = _validate_class(department_id, batch, semester, section, teacher_id, departments, teachers)
        if error: flash(error, "danger")
        else:
            row.department_id, row.batch, row.semester = department_id, batch, semester
            row.section, row.class_teacher_id = section, teacher_id or None
            try:
                db.session.commit(); flash("Class updated.", "success"); return redirect(url_for("academic.classes"))
            except IntegrityError:
                db.session.rollback(); flash("Another class already has those details.", "danger")
    return render_template("academic/class_form.html", departments=departments, teachers=teachers, class_group=row)


@academic_bp.route("/classes/<int:class_id>/toggle", methods=["POST"])
@roles_required("HOD")
def toggle_class(class_id):
    row = db.session.get(ClassGroup, class_id)
    if row is None: abort(404)
    row.is_active = not row.is_active
    db.session.commit()
    flash("Class archived." if not row.is_active else "Class reactivated.", "success")
    return redirect(url_for("academic.classes"))


@academic_bp.route("/subjects")
@roles_required("HOD")
def subjects():
    rows = Subject.query.order_by(Subject.semester, Subject.code).all()
    return render_template("academic/subjects.html", subjects=rows)


def _subject_form_data():
    return Department.query.filter_by(is_active=True).order_by(Department.name).all()


def _validate_subject(department_id, code, name, semester, credits, departments):
    if not any(d.id == department_id for d in departments): return "Choose a valid department."
    if not SUBJECT_CODE_RE.match(code): return "Code must be 2-15 letters, digits or hyphens."
    if not 2 <= len(name) <= 120: return "Subject name must be 2-120 characters."
    if semester is None or not 1 <= semester <= 6: return "Semester must be between 1 and 6."
    if credits is None or not 1 <= credits <= 6: return "Credits must be between 1 and 6."
    return None


@academic_bp.route("/subjects/new", methods=["GET", "POST"])
@roles_required("HOD")
def new_subject():
    departments = _subject_form_data()
    if request.method == "POST":
        department_id = request.form.get("department_id", type=int)
        code = request.form.get("code", "").strip().upper()
        name = request.form.get("name", "").strip()
        semester = request.form.get("semester", type=int)
        credits = request.form.get("credits", type=int)
        error = _validate_subject(department_id, code, name, semester, credits, departments)
        if error: flash(error, "danger")
        else:
            db.session.add(Subject(department_id=department_id, code=code, name=name, semester=semester, credits=credits))
            try:
                db.session.commit(); flash("Subject created.", "success"); return redirect(url_for("academic.subjects"))
            except IntegrityError:
                db.session.rollback(); flash("That subject code already exists.", "danger")
    return render_template("academic/subject_form.html", departments=departments, subject=None)


@academic_bp.route("/subjects/<int:subject_id>/edit", methods=["GET", "POST"])
@roles_required("HOD")
def edit_subject(subject_id):
    subject = db.session.get(Subject, subject_id)
    if subject is None: abort(404)
    departments = _subject_form_data()
    if request.method == "POST":
        department_id = request.form.get("department_id", type=int)
        code = request.form.get("code", "").strip().upper()
        name = request.form.get("name", "").strip()
        semester = request.form.get("semester", type=int)
        credits = request.form.get("credits", type=int)
        error = _validate_subject(department_id, code, name, semester, credits, departments)
        if error: flash(error, "danger")
        else:
            subject.department_id, subject.code, subject.name = department_id, code, name
            subject.semester, subject.credits = semester, credits
            try:
                db.session.commit(); flash("Subject updated.", "success"); return redirect(url_for("academic.subjects"))
            except IntegrityError:
                db.session.rollback(); flash("That subject code already exists.", "danger")
    return render_template("academic/subject_form.html", departments=departments, subject=subject)


@academic_bp.route("/subjects/<int:subject_id>/toggle", methods=["POST"])
@roles_required("HOD")
def toggle_subject(subject_id):
    subject = db.session.get(Subject, subject_id)
    if subject is None: abort(404)
    subject.is_active = not subject.is_active
    db.session.commit()
    flash(f"{subject.code} {'activated' if subject.is_active else 'archived'}.", "success")
    return redirect(url_for("academic.subjects"))
