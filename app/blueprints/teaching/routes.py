from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import ClassGroup, Subject, TeachingAssignment
from app.models.user import User
from app.services.authorization import roles_required

teaching_bp = Blueprint("teaching", __name__, url_prefix="/teaching")

TEACHING_ROLES = ("LECTURER", "CLASS_TEACHER")


def form_choices():
    staff = (
        User.query.filter(User.role.in_(TEACHING_ROLES), User.status == "ACTIVE")
        .order_by(User.name)
        .all()
    )
    subjects = (
        Subject.query.filter_by(is_active=True)
        .order_by(Subject.semester, Subject.code)
        .all()
    )
    classes = (
        ClassGroup.query.filter_by(is_active=True)
        .order_by(ClassGroup.batch.desc(), ClassGroup.semester, ClassGroup.section)
        .all()
    )
    return staff, subjects, classes


def active_clash(subject_id, class_group_id, ignore_id=None):
    """Another active assignment for the same subject in the same class."""
    query = TeachingAssignment.query.filter_by(
        subject_id=subject_id, class_group_id=class_group_id, is_active=True
    )
    if ignore_id:
        query = query.filter(TeachingAssignment.id != ignore_id)
    return query.first()


@teaching_bp.route("/")
@roles_required("HOD")
def assignment_list():
    status = request.args.get("status", "all").lower()

    query = TeachingAssignment.query

    if status == "active":
        query = query.filter_by(is_active=True)
    elif status == "archived":
        query = query.filter_by(is_active=False)
    else:
        status = "all"

    rows = query.order_by(
        TeachingAssignment.class_group_id,
        TeachingAssignment.subject_id
    ).all()

    return render_template(
        "teaching/assignment_list.html",
        assignments=rows,
        current_status=status
    )


@teaching_bp.route("/new", methods=["GET", "POST"])
@roles_required("HOD")
def new_assignment():
    staff, subjects, classes = form_choices()

    if request.method == "POST":
        lecturer_id = request.form.get("lecturer_id", type=int)
        subject_id = request.form.get("subject_id", type=int)
        class_group_id = request.form.get("class_group_id", type=int)

        lecturer = next((u for u in staff if u.id == lecturer_id), None)
        subject = next((s for s in subjects if s.id == subject_id), None)
        class_group = next((c for c in classes if c.id == class_group_id), None)

        error = None
        if lecturer is None:
            error = "Choose a valid lecturer."
        elif subject is None:
            error = "Choose a valid subject."
        elif class_group is None:
            error = "Choose a valid class."
        elif (
            subject.semester != class_group.semester
            or subject.department_id != class_group.department_id
        ):
            error = "That subject belongs to a different semester or department than the class."
        else:
            clash = active_clash(subject.id, class_group.id)
            if clash:
                error = (
                    f"{subject.code} is already assigned to {clash.lecturer.name} "
                    f"for this class."
                )

        if error:
            flash(error, "danger")
        else:
            existing = TeachingAssignment.query.filter_by(
                lecturer_id=lecturer.id,
                subject_id=subject.id,
                class_group_id=class_group.id,
            ).first()
            if existing:
                existing.is_active = True
            else:
                db.session.add(
                    TeachingAssignment(
                        lecturer_id=lecturer.id,
                        subject_id=subject.id,
                        class_group_id=class_group.id,
                    )
                )
            try:
                db.session.commit()
                flash("Assignment saved.", "success")
                return redirect(url_for("teaching.assignment_list"))
            except IntegrityError:
                db.session.rollback()
                flash("That assignment already exists.", "danger")

    return render_template(
        "teaching/assignment_form.html",
        staff=staff,
        subjects=subjects,
        classes=classes,
    )


@teaching_bp.route("/<int:assignment_id>/edit", methods=["GET", "POST"])
@roles_required("HOD")
def edit_assignment(assignment_id):
    assignment = db.session.get(TeachingAssignment, assignment_id)
    if assignment is None:
        abort(404)

    staff, _subjects, _classes = form_choices()
    if request.method == "POST":
        lecturer_id = request.form.get("lecturer_id", type=int)
        lecturer = next((person for person in staff if person.id == lecturer_id), None)
        if lecturer is None:
            flash("Choose an active lecturer or class teacher.", "danger")
        else:
            assignment.lecturer_id = lecturer.id
            try:
                db.session.commit()
                flash("Teaching assignment updated. Existing assessments, marks and attendance were preserved.", "success")
                return redirect(url_for("teaching.assignment_list"))
            except IntegrityError:
                db.session.rollback()
                flash("This lecturer already has the same class and subject assignment.", "danger")

    return render_template(
        "teaching/assignment_edit.html", assignment=assignment, staff=staff
    )


@teaching_bp.route("/<int:assignment_id>/toggle", methods=["POST"])
@roles_required("HOD")
def toggle_assignment(assignment_id):
    assignment = db.session.get(TeachingAssignment, assignment_id)
    if assignment is None:
        abort(404)

    if not assignment.is_active:
        clash = active_clash(
            assignment.subject_id, assignment.class_group_id, ignore_id=assignment.id
        )
        if clash:
            flash(
                f"Cannot activate: {clash.lecturer.name} already teaches this subject "
                f"in this class.",
                "danger",
            )
            return redirect(url_for("teaching.assignment_list"))

    assignment.is_active = not assignment.is_active
    db.session.commit()
    flash("Assignment updated.", "success")
    return redirect(url_for("teaching.assignment_list"))