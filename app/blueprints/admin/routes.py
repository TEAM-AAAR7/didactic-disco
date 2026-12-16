import secrets
from flask import Blueprint, abort, flash, redirect, url_for, request, render_template
from flask_login import current_user
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models.user import User
from app.services.authorization import roles_required


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def managed_roles():
    """Principal manages HODs; HOD manages staff and students."""
    if current_user.role == "PRINCIPAL":
        return ("HOD",)
    return ("CLASS_TEACHER", "LECTURER", "STUDENT")


@admin_bp.route("/users")
@roles_required("PRINCIPAL", "HOD")
def users():
    all_users = User.query.filter(User.role.in_(managed_roles())).order_by(User.role, User.login_id).all()
    return render_template("admin/users.html", users=all_users, roles=managed_roles())


@admin_bp.route("/users/create", methods=["POST"])
@roles_required("PRINCIPAL", "HOD")
def create_user():
    login_id = request.form.get("login_id", "").strip()
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    role = request.form.get("role", "")
    if not login_id or not name or not email:
        flash("Login ID, name and email are required.", "danger")
        return redirect(url_for("admin.users"))
    if role not in managed_roles():
        flash("Invalid role.", "danger")
        return redirect(url_for("admin.users"))
    temp_password = secrets.token_urlsafe(9)
    user = User(login_id=login_id, name=name, email=email, role=role,
                status="ACTIVE", must_change_password=1)
    user.set_password(temp_password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("That login ID or email already exists.", "danger")
        return redirect(url_for("admin.users"))
    flash(f"User {login_id} created. Temporary password (shown once): {temp_password}", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@roles_required("PRINCIPAL", "HOD")
def edit_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.role not in managed_roles():
        abort(403)
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        if not name or "@" not in email:
            flash("Enter a name and a valid email.", "danger")
        elif User.query.filter(User.email == email, User.id != user.id).first():
            flash("That email is already used.", "danger")
        else:
            user.name, user.email = name, email
            db.session.commit()
            flash("Account updated.", "success")
            return redirect(url_for("admin.users"))
    return render_template("admin/user_edit.html", user=user)


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@roles_required("PRINCIPAL", "HOD")
def toggle_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.id != current_user.id and user.role not in managed_roles():
        abort(403)
    if user.id == current_user.id:
        flash("You cannot deactivate your own account.", "warning")
        return redirect(url_for("admin.users"))
    user.status = "INACTIVE" if user.status == "ACTIVE" else "ACTIVE"
    db.session.commit()
    flash(f"{user.login_id} is now {user.status.lower()}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/reset-password", methods=["POST"])
@roles_required("PRINCIPAL", "HOD")
def reset_user_password(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.id != current_user.id and user.role not in managed_roles():
        abort(403)
    if user.id == current_user.id:
        flash("Use the change-password page to change your own password.", "warning")
        return redirect(url_for("admin.users"))
    temporary = secrets.token_urlsafe(9)
    user.set_password(temporary)
    user.must_change_password = 1
    user.failed_attempts = 0
    user.locked_until = None
    db.session.commit()
    flash(f"Password reset for {user.login_id}. Temporary password (shown once): {temporary}", "success")
    return redirect(url_for("admin.users"))