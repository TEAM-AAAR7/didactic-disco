from datetime import date, datetime, timezone
from pathlib import Path
from flask_login import login_required
import secrets

from flask import (
    Blueprint, abort, current_app, flash, redirect, render_template, request,
    send_file, url_for,
)
from flask_login import current_user
from sqlalchemy.orm import joinedload
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import (
    AssignmentSubmission, Student, StudentAssignment, TeachingAssignment,
)
from app.services.authorization import roles_required

assignments_bp = Blueprint("assignments", __name__, url_prefix="/assignments")
STAFF_ROLES = ("HOD", "LECTURER", "CLASS_TEACHER")
ALLOWED_EXTENSIONS = {"pdf", "doc", "docx", "txt", "rtf", "odt"}


def staff_teaching_options():
    query = TeachingAssignment.query.filter_by(is_active=True).options(
        joinedload(TeachingAssignment.class_group),
        joinedload(TeachingAssignment.subject),
        joinedload(TeachingAssignment.lecturer),
    )
    if current_user.role in ("LECTURER", "CLASS_TEACHER"):
        query = query.filter_by(lecturer_id=current_user.id)
    return query.order_by(
        TeachingAssignment.class_group_id, TeachingAssignment.subject_id
    ).all()


def staff_can_access(student_assignment):
    link = student_assignment.teaching_assignment
    if current_user.role == "HOD":
        return True
    return current_user.role in ("LECTURER", "CLASS_TEACHER") and link.lecturer_id == current_user.id


def student_for_current_user():
    return Student.query.filter_by(user_id=current_user.id).first()


def upload_directory():
    path = Path(current_app.instance_path) / "student_assignment_uploads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def valid_upload(file_storage):
    if not file_storage or not file_storage.filename:
        return None
    safe_name = secure_filename(file_storage.filename)
    if not safe_name or "." not in safe_name:
        return None
    extension = safe_name.rsplit(".", 1)[1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        return None
    return safe_name


@assignments_bp.route("/")
@roles_required(*STAFF_ROLES)
def index():
    query = StudentAssignment.query.options(
        joinedload(StudentAssignment.teaching_assignment).joinedload(TeachingAssignment.subject),
        joinedload(StudentAssignment.teaching_assignment).joinedload(TeachingAssignment.class_group),
        joinedload(StudentAssignment.teaching_assignment).joinedload(TeachingAssignment.lecturer),
    )
    if current_user.role in ("LECTURER", "CLASS_TEACHER"):
        query = query.join(TeachingAssignment).filter(
            TeachingAssignment.lecturer_id == current_user.id
        )
    rows = query.order_by(StudentAssignment.created_at.desc()).all()
    return render_template("assignments/staff_list.html", assignments=rows)


@assignments_bp.route("/new", methods=["GET", "POST"])
@roles_required(*STAFF_ROLES)
def create():
    options = staff_teaching_options()
    if not options:
        flash("No active teaching assignment is available for your account.", "warning")
        return redirect(url_for("assignments.index") if current_user.role == "HOD" else url_for("dashboard.home"))

    if request.method == "POST":
        teaching_assignment_id = request.form.get("teaching_assignment_id", type=int)
        link = next((item for item in options if item.id == teaching_assignment_id), None)
        title = request.form.get("title", "").strip()
        instructions = request.form.get("instructions", "").strip()
        due_raw = request.form.get("due_date", "").strip()
        marks_raw = request.form.get("max_marks", "").strip()
        due_date = None
        max_marks = None
        error = None

        if link is None:
            error = "Choose a valid class, subject and lecturer assignment."
        elif not 3 <= len(title) <= 120:
            error = "Assignment title must be 3-120 characters."
        elif not 5 <= len(instructions) <= 10000:
            error = "Instructions must be 5-10,000 characters."
        elif due_raw:
            try:
                due_date = date.fromisoformat(due_raw)
            except ValueError:
                error = "Enter a valid due date."
        if error is None and marks_raw:
            try:
                max_marks = int(marks_raw)
                if not 1 <= max_marks <= 10000:
                    raise ValueError
            except ValueError:
                error = "Maximum marks must be a whole number between 1 and 10,000."

        if error:
            flash(error, "danger")
        else:
            item = StudentAssignment(
                teaching_assignment_id=link.id,
                title=title,
                instructions=instructions,
                due_date=due_date,
                max_marks=max_marks,
                is_published=True,
                created_by=current_user.id,
            )
            db.session.add(item)
            db.session.commit()
            flash("Assignment published for the selected class.", "success")
            return redirect(url_for("assignments.index"))

    return render_template("assignments/create.html", teaching_options=options)


@assignments_bp.route("/mine")
@roles_required("STUDENT")
def mine():
    student = student_for_current_user()
    if student is None:
        abort(404)
    rows = (
        StudentAssignment.query.join(TeachingAssignment)
        .filter(
            TeachingAssignment.class_group_id == student.class_group_id,
            TeachingAssignment.is_active.is_(True),
            StudentAssignment.is_published.is_(True),
        )
        .options(joinedload(StudentAssignment.teaching_assignment).joinedload(TeachingAssignment.subject))
        .order_by(StudentAssignment.due_date.is_(None), StudentAssignment.due_date, StudentAssignment.created_at.desc())
        .all()
    )
    submissions = {
        submission.assignment_id: submission
        for submission in AssignmentSubmission.query.filter_by(student_id=student.id).all()
    }
    return render_template("assignments/student_list.html", assignments=rows, submissions=submissions, today=date.today())


@assignments_bp.route("/<int:assignment_id>")
@login_required
def detail(assignment_id):
    item = db.session.get(StudentAssignment, assignment_id)
    if item is None or not item.is_published:
        abort(404)

    if current_user.role in STAFF_ROLES:
        if not staff_can_access(item):
            abort(404)
        submissions = (
            AssignmentSubmission.query.filter_by(assignment_id=item.id)
            .options(joinedload(AssignmentSubmission.student).joinedload(Student.user))
            .order_by(AssignmentSubmission.submitted_at.desc()).all()
        )
        return render_template("assignments/staff_detail.html", assignment=item, submissions=submissions)

    if current_user.role != "STUDENT":
        abort(403)
    student = student_for_current_user()
    if (
        student is None
        or not item.teaching_assignment.is_active
        or student.class_group_id != item.teaching_assignment.class_group_id
    ):
        abort(404)
    submission = AssignmentSubmission.query.filter_by(
        assignment_id=item.id, student_id=student.id
    ).first()
    return render_template("assignments/student_detail.html", assignment=item, submission=submission, today=date.today())


@assignments_bp.route("/<int:assignment_id>/submit", methods=["POST"])
@roles_required("STUDENT")
def submit(assignment_id):
    item = db.session.get(StudentAssignment, assignment_id)
    student = student_for_current_user()
    if item is None or not item.is_published or student is None:
        abort(404)
    if (
        not item.teaching_assignment.is_active
        or student.class_group_id != item.teaching_assignment.class_group_id
    ):
        abort(404)
    if item.due_date and item.due_date < date.today():
        flash("The submission deadline has passed. Contact your lecturer if an extension is needed.", "danger")
        return redirect(url_for("assignments.detail", assignment_id=item.id))

    answer_text = request.form.get("answer_text", "").strip()
    uploaded = request.files.get("submission_file")
    safe_name = valid_upload(uploaded)
    if uploaded and uploaded.filename and not safe_name:
        flash("Allowed file types: PDF, DOC, DOCX, TXT, RTF and ODT.", "danger")
        return redirect(url_for("assignments.detail", assignment_id=item.id))
    if len(answer_text) > 20000:
        flash("Text submission must be 20,000 characters or fewer.", "danger")
        return redirect(url_for("assignments.detail", assignment_id=item.id))

    existing = AssignmentSubmission.query.filter_by(
        assignment_id=item.id, student_id=student.id
    ).first()
    if not answer_text and not safe_name and not (existing and (existing.answer_text or existing.stored_filename)):
        flash("Enter an answer or attach a file before submitting.", "danger")
        return redirect(url_for("assignments.detail", assignment_id=item.id))

    if existing is None:
        existing = AssignmentSubmission(assignment_id=item.id, student_id=student.id)
        db.session.add(existing)

    old_path = None
    if safe_name:
        if existing.stored_filename:
            old_path = upload_directory() / existing.stored_filename
        stored_name = secrets.token_hex(24) + "." + safe_name.rsplit(".", 1)[1].lower()
        uploaded.save(upload_directory() / stored_name)
        existing.stored_filename = stored_name
        existing.original_filename = safe_name
    if answer_text:
        existing.answer_text = answer_text
    existing.submitted_at = datetime.now(timezone.utc)
    db.session.commit()
    if old_path and old_path.exists():
        old_path.unlink()
    flash("Your assignment submission has been saved.", "success")
    return redirect(url_for("assignments.detail", assignment_id=item.id))


@assignments_bp.route("/submissions/<int:submission_id>/file")
@roles_required(*STAFF_ROLES)
def download_submission(submission_id):
    submission = db.session.get(AssignmentSubmission, submission_id)
    if submission is None or not staff_can_access(submission.assignment):
        abort(404)
    if not submission.stored_filename:
        abort(404)
    path = upload_directory() / submission.stored_filename
    if not path.is_file():
        abort(404)
    return send_file(
        path,
        as_attachment=True,
        download_name=submission.original_filename or "student-submission",
    )

@assignments_bp.route("/submissions/<int:submission_id>/grade", methods=["POST"])
@roles_required(*STAFF_ROLES)
def grade_submission(submission_id):
    submission = db.session.get(AssignmentSubmission, submission_id)
    if submission is None or not staff_can_access(submission.assignment):
        abort(404)

    assignment = submission.assignment
    marks_raw = request.form.get("marks_awarded", "").strip()
    feedback = request.form.get("feedback", "").strip()
    error = None
    marks = None

    if not marks_raw:
        error = "Enter marks."
    else:
        try:
            marks = int(marks_raw)
        except ValueError:
            error = "Marks must be a whole number."
        else:
            if marks < 0:
                error = "Marks cannot be negative."
            elif assignment.max_marks is not None and marks > assignment.max_marks:
                error = f"Marks cannot exceed {assignment.max_marks}."
            elif marks > 10000:
                error = "Marks are too large."

    if error is None and len(feedback) > 5000:
        error = "Feedback must be 5,000 characters or fewer."

    if error:
        flash(error, "danger")
    else:
        submission.marks_awarded = marks
        submission.feedback = feedback or None
        submission.graded_by = current_user.id
        submission.graded_at = datetime.now(timezone.utc)
        db.session.commit()
        flash("Grade saved.", "success")

    return redirect(url_for("assignments.detail", assignment_id=assignment.id))


@assignments_bp.route("/<int:assignment_id>/edit", methods=["GET", "POST"])
@roles_required(*STAFF_ROLES)
def edit(assignment_id):
    item = db.session.get(StudentAssignment, assignment_id)
    if item is None or not staff_can_access(item):
        abort(404)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        instructions = request.form.get("instructions", "").strip()
        due_raw = request.form.get("due_date", "").strip()
        marks_raw = request.form.get("max_marks", "").strip()
        due_date = None
        max_marks = None
        error = None

        if not 3 <= len(title) <= 120:
            error = "Assignment title must be 3-120 characters."
        elif not 5 <= len(instructions) <= 10000:
            error = "Instructions must be 5-10,000 characters."
        elif due_raw:
            try:
                due_date = date.fromisoformat(due_raw)
            except ValueError:
                error = "Enter a valid due date."
        if error is None and marks_raw:
            try:
                max_marks = int(marks_raw)
                if not 1 <= max_marks <= 10000:
                    raise ValueError
            except ValueError:
                error = "Maximum marks must be a whole number between 1 and 10,000."

        if error:
            flash(error, "danger")
        else:
            item.title = title
            item.instructions = instructions
            item.due_date = due_date
            item.max_marks = max_marks
            db.session.commit()
            flash("Assignment updated.", "success")
            return redirect(url_for("assignments.detail", assignment_id=item.id))

    return render_template("assignments/edit.html", assignment=item)
