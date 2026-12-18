"""First-time setup: the Principal creates the organisation's first account.

Principal -> creates HOD accounts -> HOD creates staff -> Class Teacher adds students.
"""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError

from app.blueprints.auth.routes import password_error
from app.extensions import db
from app.models.user import User

registration_bp = Blueprint("registration", __name__)


@registration_bp.route("/auth/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.home"))
    # Only one Principal can ever be created from this public page.
    if User.query.filter_by(role="PRINCIPAL").first():
        flash("Your organisation is already set up. Ask your Principal or HOD for a login.", "info")
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        login_id = request.form.get("login_id", "").strip()
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        error = password_error(password)
        if not login_id or not name or "@" not in email:
            error = "Login ID, name and a valid email are required."
        elif not error and password != request.form.get("confirm_password", ""):
            error = "Passwords do not match."

        if error:
            flash(error, "danger")
        else:
            user = User(login_id=login_id, name=name, email=email,
                        role="PRINCIPAL", status="ACTIVE", must_change_password=0)
            user.set_password(password)
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("That login ID or email already exists.", "danger")
            else:
                flash("Principal account created. Log in and create your HOD account.", "success")
                return redirect(url_for("auth.login"))

    return render_template("registration/register.html", form=request.form)


@registration_bp.app_context_processor
def inject_principal_flag():
    try:
        exists = User.query.filter_by(role="PRINCIPAL").first() is not None
    except Exception:
        exists = True
    return {"principal_exists": exists}