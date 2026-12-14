import secrets

from flask import Blueprint, render_template, request, redirect, url_for, flash
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.user import User
from app.services.authorization import roles_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

VALID_ROLES = ("HOD", "CLASS_TEACHER", "LECTURER", "STUDENT")

@admin_bp.route("/users")
@roles_required("HOD")
def users():
    all_users = User.query.order_by(User.role, User.login_id).all()
    return render_template("admin/users.html", users=all_users, roles=VALID_ROLES)

@admin_bp.route("/users/create", methods=["POST"])
@roles_required("HOD")
def create_user():
    login_id = request.form.get("login_id", "").strip()
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    role = request.form.get("role", "")

    if not login_id or not name or not email:
        flash("Login ID, name and email are required.", "danger")
        return redirect(url_for("admin.users"))
    if role not in VALID_ROLES:
        flash("Invalid role.", "danger")
        return redirect(url_for("admin.users"))

    temp_password = secrets.token_urlsafe(8)
    user = User(
        login_id=login_id,
        name=name,
        email=email,
        role=role,
        status="ACTIVE",
        must_change_password=1,
    )
    user.set_password(temp_password)
    db.session.add(user)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("That login ID or email already exists.", "danger")
        return redirect(url_for("admin.users"))

    flash(f"User {login_id} created. Temporary password: {temp_password} (shown once)", "success")
    return redirect(url_for("admin.users"))