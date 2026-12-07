import re
import secrets
import string

from flask import Blueprint, flash, redirect, render_template, request, url_for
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


def temp_password(length=10):
    chars = string.ascii_letters + string.digits
    return "".join(secrets.choice(chars) for _ in range(length))


def active_classes():
    return (
        ClassGroup.query.filter_by(is_active=True)
        .order_by(ClassGroup.batch.desc(), ClassGroup.semester, ClassGroup.section)
        .all()
    )


@students_bp.route("/")
@roles_required("HOD")
def student_list():
    class_id = request.args.get("class_id", type=int)
    query = Student.query
    if class_id:
        query = query.filter_by(class_group_id=class_id)
    rows = query.order_by(Student.register_no).all()
    return render_template(
        "students/student_list.html",
        students=rows,
        classes=active_classes(),
        class_id=class_id,
    )


@students_bp.route("/new", methods=["GET", "POST"])
@roles_required("HOD")
def new_student():
    classes = active_classes()

    if request.method == "POST":
        register_no = request.form.get("register_no", "").strip().upper()
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        class_group_id = request.form.get("class_group_id", type=int)

        error = None
        if not REG_RE.match(register_no):
            error = "Register number must be 4-20 letters or digits."
        elif not 2 <= len(name) <= 100:
            error = "Name must be 2-100 characters."
        elif not EMAIL_RE.match(email) or len(email) > 120:
            error = "Enter a valid email address."
        elif phone and not PHONE_RE.match(phone):
            error = "Phone must be exactly 10 digits."
        elif not any(c.id == class_group_id for c in classes):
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