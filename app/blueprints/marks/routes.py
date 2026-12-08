import math
from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Assessment, Mark, Student, TeachingAssignment
from app.models.assessment import CATEGORIES
from app.models.user import User
from app.services.authorization import roles_required

marks_bp = Blueprint("marks", __name__, url_prefix="/marks")

MAX_ALLOWED = 200


def own_assignment_or_404(assignment_id):
    assignment = db.session.get(TeachingAssignment, assignment_id)
    if (
        assignment is None
        or not assignment.is_active
        or assignment.lecturer_id != current_user.id
    ):
        abort(404)
    return assignment


def own_assessment_or_404(assessment_id):
    assessment = db.session.get(Assessment, assessment_id)
    if (
        assessment is None
        or not assessment.is_active
        or assessment.assignment.lecturer_id != current_user.id
    ):
        abort(404)
    return assessment


def class_students(class_group_id):
    return (
        Student.query.join(User, Student.user_id == User.id)
        .filter(Student.class_group_id == class_group_id, User.status == "ACTIVE")
        .order_by(Student.register_no)
        .all()
    )


@marks_bp.route("/")
@roles_required("LECTURER", "CLASS_TEACHER")
def index():
    assignments = (
        TeachingAssignment.query.filter_by(lecturer_id=current_user.id, is_active=True)
        .order_by(TeachingAssignment.class_group_id, TeachingAssignment.subject_id)
        .all()
    )
    assessments = {
        a.id: Assessment.query.filter_by(assignment_id=a.id, is_active=True)
        .order_by(Assessment.created_at)
        .all()
        for a in assignments
    }
    return render_template(
        "marks/index.html", assignments=assignments, assessments=assessments
    )


@marks_bp.route("/assignment/<int:assignment_id>/new", methods=["GET", "POST"])
@roles_required("LECTURER", "CLASS_TEACHER")
def new_assessment(assignment_id):
    assignment = own_assignment_or_404(assignment_id)
    form = {"name": "", "category": CATEGORIES[0], "max_marks": "", "assessment_date": ""}

    if request.method == "POST":
        form["name"] = request.form.get("name", "").strip()
        form["category"] = request.form.get("category", "")
        form["max_marks"] = request.form.get("max_marks", "").strip()
        form["assessment_date"] = request.form.get("assessment_date", "").strip()

        errors = []
        if not form["name"] or len(form["name"]) > 60:
            errors.append("Name is required (maximum 60 characters).")
        if form["category"] not in CATEGORIES:
            errors.append("Choose a valid category.")
        try:
            max_marks = int(form["max_marks"])
            if not 1 <= max_marks <= MAX_ALLOWED:
                raise ValueError
        except ValueError:
            max_marks = None
            errors.append(f"Maximum marks must be a whole number from 1 to {MAX_ALLOWED}.")
        a_date = None
        if form["assessment_date"]:
            try:
                a_date = date.fromisoformat(form["assessment_date"])
            except ValueError:
                errors.append("Enter a valid date.")
        if not errors and Assessment.query.filter_by(
            assignment_id=assignment.id, name=form["name"]
        ).first():
            errors.append("An assessment with this name already exists for this class.")

        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            db.session.add(
                Assessment(
                    assignment_id=assignment.id,
                    name=form["name"],
                    category=form["category"],
                    max_marks=max_marks,
                    assessment_date=a_date,
                    created_by=current_user.id,
                )
            )
            try:
                db.session.commit()
                flash("Assessment created. Now enter the marks.", "success")
                created = Assessment.query.filter_by(
                    assignment_id=assignment.id, name=form["name"]
                ).first()
                return redirect(url_for("marks.enter", assessment_id=created.id))
            except IntegrityError:
                db.session.rollback()
                flash("Could not create the assessment. Please try again.", "danger")

    return render_template(
        "marks/assessment_form.html",
        assignment=assignment,
        categories=CATEGORIES,
        form=form,
    )


@marks_bp.route("/assessment/<int:assessment_id>/enter", methods=["GET", "POST"])
@roles_required("LECTURER", "CLASS_TEACHER")
def enter(assessment_id):
    assessment = own_assessment_or_404(assessment_id)
    students = class_students(assessment.assignment.class_group_id)
    existing = {m.student_id: m for m in assessment.marks}

    values = {}
    for s in students:
        m = existing.get(s.id)
        if m is None:
            values[s.id] = ""
        elif m.is_absent:
            values[s.id] = "AB"
        else:
            values[s.id] = f"{m.marks_obtained:g}"

    if request.method == "POST":
        parsed, errors = {}, []
        for s in students:
            raw = request.form.get(f"marks_{s.id}", "").strip().upper()
            values[s.id] = raw
            if raw == "":
                parsed[s.id] = None                      # no mark / clear
            elif raw in ("AB", "ABSENT"):
                parsed[s.id] = "AB"
            else:
                try:
                    value = float(raw)
                    if not math.isfinite(value) or not 0 <= value <= assessment.max_marks:
                        raise ValueError
                    parsed[s.id] = round(value, 2)
                except ValueError:
                    errors.append(f"{s.register_no}: enter 0 to {assessment.max_marks}, or AB.")

        if errors:
            for e in errors[:5]:
                flash(e, "danger")
            if len(errors) > 5:
                flash(f"...and {len(errors) - 5} more invalid entries.", "danger")
        else:
            for s in students:
                value = parsed[s.id]
                mark = existing.get(s.id)
                if value is None:
                    if mark:
                        db.session.delete(mark)
                    continue
                absent = value == "AB"
                if mark is None:
                    mark = Mark(
                        assessment_id=assessment.id,
                        student_id=s.id,
                        entered_by=current_user.id,
                    )
                    db.session.add(mark)
                mark.is_absent = absent
                mark.marks_obtained = None if absent else value
                mark.entered_by = current_user.id
            try:
                db.session.commit()
                flash("Marks saved.", "success")
                return redirect(url_for("marks.enter", assessment_id=assessment.id))
            except IntegrityError:
                db.session.rollback()
                flash("Could not save marks. Please try again.", "danger")

    return render_template(
        "marks/enter.html", assessment=assessment, students=students, values=values
    )


@marks_bp.route("/assessment/<int:assessment_id>/deactivate", methods=["POST"])
@roles_required("LECTURER", "CLASS_TEACHER")
def deactivate(assessment_id):
    assessment = own_assessment_or_404(assessment_id)
    assessment.is_active = False   # archived, never deleted
    db.session.commit()
    flash("Assessment archived.", "success")
    return redirect(url_for("marks.index"))