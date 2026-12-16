import csv
import io
import re
import secrets
import string
from itertools import islice

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import ClassGroup, Student
from app.models.user import User
from app.services.authorization import roles_required

students_bp = Blueprint("students", __name__, url_prefix="/students")

STUDENT_ROLE = "STUDENT"
REG_RE = re.compile(r"^[A-Za-z0-9]{4,20}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\d{10}$")

MAX_UPLOAD_BYTES = 512 * 1024
MAX_ROWS = 300
REQUIRED_HEADERS = {"register_no", "name", "email"}


def temp_password(length=10):
    chars = string.ascii_letters + string.digits
    return "".join(secrets.choice(chars) for _ in range(length))


def active_classes():
    query = ClassGroup.query.filter_by(is_active=True)
    if current_user.is_authenticated and current_user.role == "CLASS_TEACHER":
        query = query.filter_by(class_teacher_id=current_user.id)
    return query.order_by(
        ClassGroup.batch.desc(), ClassGroup.semester, ClassGroup.section
    ).all()


def validate_student_fields(register_no, name, email, phone):
    if not REG_RE.match(register_no):
        return "Register number must be 4-20 letters or digits."
    if not 2 <= len(name) <= 100:
        return "Name must be 2-100 characters."
    if not EMAIL_RE.match(email) or len(email) > 120:
        return "Enter a valid email address."
    if phone and not PHONE_RE.match(phone):
        return "Phone must be exactly 10 digits."
    return None


# ---------- List ----------

@students_bp.route("/")
@roles_required("HOD", "CLASS_TEACHER")
def student_list():
    class_id = request.args.get("class_id", type=int)
    query = Student.query
    allowed_classes = active_classes()
    allowed_ids = [c.id for c in allowed_classes]
    if current_user.role == "CLASS_TEACHER":
        query = query.filter(Student.class_group_id.in_(allowed_ids))
    if class_id:
        if class_id not in allowed_ids:
            abort(404)
        query = query.filter_by(class_group_id=class_id)
    q = request.args.get("q", "").strip()[:50]
    if q:
        like = f"%{q}%"
        query = query.join(User, Student.user_id == User.id).filter(
            or_(
                Student.register_no.ilike(like),
                User.name.ilike(like),
                User.email.ilike(like),
            )
        )
    rows = query.order_by(Student.register_no).all()
    return render_template(
        "students/student_list.html",
        students=rows,
        classes=allowed_classes,
        class_id=class_id,
        q=q,
    )


# ---------- Create one ----------

@students_bp.route("/new", methods=["GET", "POST"])
@roles_required("HOD", "CLASS_TEACHER")
def new_student():
    classes = active_classes()
    if not classes:
        flash("No active class is assigned to your account. Contact your HOD.", "warning")
        return redirect(url_for("dashboard.home"))

    if request.method == "POST":
        register_no = request.form.get("register_no", "").strip().upper()
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        class_group_id = request.form.get("class_group_id", type=int)

        error = validate_student_fields(register_no, name, email, phone)
        if error is None and not any(c.id == class_group_id for c in classes):
            error = "Choose a valid class."

        if error:
            flash(error, "danger")
        else:
            password = temp_password()
            user = User(
                login_id=register_no,
                name=name,
                email=email,
                role=STUDENT_ROLE,
                status="ACTIVE",
                must_change_password=1,
            )
            user.set_password(password)
            try:
                db.session.add(user)
                db.session.flush()
                db.session.add(
                    Student(
                        user_id=user.id,
                        register_no=register_no,
                        class_group_id=class_group_id,
                        phone=phone or None,
                    )
                )
                db.session.commit()
                flash(
                    f"Student created. Login ID: {register_no} | "
                    f"Temporary password (shown once): {password}",
                    "success",
                )
                return redirect(url_for("students.student_list"))
            except IntegrityError:
                db.session.rollback()
                flash("That register number or email already exists.", "danger")

    return render_template("students/student_form.html", classes=classes)


# ---------- CSV import ----------

@students_bp.route("/import", methods=["GET", "POST"])
@roles_required("HOD")
def import_students():
    classes = active_classes()

    def show_form(message):
        flash(message, "danger")
        return render_template("students/import_form.html", classes=classes)

    if request.method == "GET":
        return render_template("students/import_form.html", classes=classes)

    class_group_id = request.form.get("class_group_id", type=int)
    target_class = next((c for c in classes if c.id == class_group_id), None)
    upload = request.files.get("file")

    if target_class is None:
        return show_form("Choose a valid class.")
    if upload is None or not upload.filename.lower().endswith(".csv"):
        return show_form("Upload a .csv file.")

    raw = upload.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        return show_form("File is too large (limit 512 KB).")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return show_form("File must be UTF-8. In Excel use Save As > CSV UTF-8.")

    reader = csv.DictReader(io.StringIO(text))
    reader.fieldnames = [h.strip().lower() for h in (reader.fieldnames or [])]
    if not REQUIRED_HEADERS.issubset(reader.fieldnames):
        return show_form("Header row must contain: register_no, name, email (phone optional).")

    rows = list(islice(reader, MAX_ROWS + 1))
    if len(rows) > MAX_ROWS:
        return show_form(f"Too many rows (limit {MAX_ROWS}).")
    if not rows:
        return show_form("The file has no data rows.")

    seen_ids = {r[0] for r in db.session.query(User.login_id)}
    seen_emails = {r[0].lower() for r in db.session.query(User.email)}

    created = []
    failed = []
    for line_no, row in enumerate(rows, start=2):
        register_no = (row.get("register_no") or "").strip().upper()
        name = (row.get("name") or "").strip()
        email = (row.get("email") or "").strip().lower()
        phone = (row.get("phone") or "").strip()

        error = validate_student_fields(register_no, name, email, phone)
        if error is None and register_no in seen_ids:
            error = "Register number already exists."
        if error is None and email in seen_emails:
            error = "Email already exists."

        if error:
            failed.append((line_no, register_no or "-", error))
            continue

        password = temp_password()
        user = User(
            login_id=register_no,
            name=name,
            email=email,
            role=STUDENT_ROLE,
            status="ACTIVE",
            must_change_password=1,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        db.session.add(
            Student(
                user_id=user.id,
                register_no=register_no,
                class_group_id=target_class.id,
                phone=phone or None,
            )
        )
        seen_ids.add(register_no)
        seen_emails.add(email)
        created.append((register_no, name, password))

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return show_form("Import failed because of a duplicate. Nothing was saved.")

    return render_template(
        "students/import_result.html",
        created=created,
        failed=failed,
        target_class=target_class,
    )


# ---------- Edit one ----------

@students_bp.route("/<int:student_id>/edit", methods=["GET", "POST"])
@roles_required("HOD", "CLASS_TEACHER")
def edit_student(student_id):
    student = db.session.get(Student, student_id)
    if student is None:
        abort(404)

    classes = active_classes()
    if current_user.role == "CLASS_TEACHER" and student.class_group_id not in [c.id for c in classes]:
        abort(404)
    if student.class_group not in classes:
        classes = [student.class_group] + classes

    form = {
        "name": student.user.name,
        "email": student.user.email,
        "phone": student.phone or "",
        "class_group_id": student.class_group_id,
    }

    if request.method == "POST":
        form["name"] = request.form.get("name", "").strip()
        form["email"] = request.form.get("email", "").strip().lower()
        form["phone"] = request.form.get("phone", "").strip()
        form["class_group_id"] = request.form.get("class_group_id", type=int)

        error = validate_student_fields(
            student.register_no, form["name"], form["email"], form["phone"]
        )
        if error is None and not any(c.id == form["class_group_id"] for c in classes):
            error = "Choose a valid class."
        if error is None:
            clash = User.query.filter(
                User.email == form["email"], User.id != student.user_id
            ).first()
            if clash:
                error = "That email is already used by another account."

        if error:
            flash(error, "danger")
        else:
            student.user.name = form["name"]
            student.user.email = form["email"]
            student.phone = form["phone"] or None
            student.class_group_id = form["class_group_id"]
            try:
                db.session.commit()
                flash("Student updated.", "success")
                return redirect(url_for("students.student_list"))
            except IntegrityError:
                db.session.rollback()
                flash("Could not save. That email may already exist.", "danger")

    return render_template(
        "students/student_edit.html", student=student, classes=classes, form=form
    )
