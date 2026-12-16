from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from app.blueprints.auth.routes import password_error
from app.blueprints.students.routes import active_classes, validate_student_fields
from app.extensions import db
from app.models import ClassGroup, RegistrationRequest, Student
from app.models.user import User
from app.services.authorization import roles_required

registration_bp = Blueprint("registration", __name__)

MAX_PENDING = 200  # stops the public form from filling the database


@registration_bp.route("/auth/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.home"))
    classes = active_classes()

    if request.method == "POST":
        register_no = request.form.get("register_no", "").strip().upper()
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        class_id = request.form.get("class_group_id", type=int)

        error = validate_student_fields(register_no, name, email, "") or password_error(password)
        if not error and password != request.form.get("confirm_password", ""):
            error = "Passwords do not match."
        if not error and not any(c.id == class_id for c in classes):
            error = "Choose your class."
        if not error and RegistrationRequest.query.count() >= MAX_PENDING:
            error = "Registration is busy. Please contact your class teacher."

        if error:
            flash(error, "danger")
        else:
            taken = (
                User.query.filter((User.login_id == register_no) | (User.email == email)).first()
                or Student.query.filter_by(register_no=register_no).first()
                or RegistrationRequest.query.filter(
                    (RegistrationRequest.register_no == register_no)
                    | (RegistrationRequest.email == email)
                ).first()
            )
            # Same reply either way, so the form cannot be used to find accounts.
            if not taken:
                db.session.add(RegistrationRequest(
                    register_no=register_no, name=name, email=email,
                    password_hash=generate_password_hash(password), class_group_id=class_id,
                ))
                db.session.commit()
            flash("Request received. You can log in after your class teacher or HOD approves it. "
                  "If you already have an account, just log in.", "success")
            return redirect(url_for("auth.login"))

    return render_template("registration/register.html", classes=classes, form=request.form)


def visible_requests():
    query = RegistrationRequest.query
    if current_user.role == "CLASS_TEACHER":
        query = query.join(ClassGroup).filter(ClassGroup.class_teacher_id == current_user.id)
    return query


@registration_bp.route("/registrations")
@roles_required("HOD", "CLASS_TEACHER")
def requests_list():
    rows = visible_requests().order_by(RegistrationRequest.created_at).all()
    return render_template("registration/requests.html", rows=rows)


@registration_bp.route("/registrations/<int:request_id>/<action>", methods=["POST"])
@roles_required("HOD", "CLASS_TEACHER")
def decide(request_id, action):
    if action not in ("approve", "reject"):
        abort(404)
    item = visible_requests().filter(RegistrationRequest.id == request_id).first()
    if item is None:
        abort(404)

    name = item.name
    try:
        if action == "approve":
            user = User(login_id=item.register_no, name=item.name, email=item.email,
                        password_hash=item.password_hash, role="STUDENT", status="ACTIVE")
            db.session.add(user)
            db.session.flush()
            db.session.add(Student(user_id=user.id, register_no=item.register_no,
                                   class_group_id=item.class_group_id))
        db.session.delete(item)
        db.session.commit()
        flash(f"{name} {'approved' if action == 'approve' else 'rejected'}.", "success")
    except IntegrityError:
        db.session.rollback()
        flash("That register number or email already has an account. Reject this request.", "danger")
    return redirect(url_for("registration.requests_list"))
