from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user

from app.extensions import db
from app.models.user import User

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def password_error(password):
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        return "Password must contain at least one letter and one number."
    return None


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        login_id = request.form.get("login_id", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(login_id=login_id).first()

        if user and user.status == "ACTIVE":
            if user.is_locked():
                flash("Too many failed attempts. Try again in 15 minutes.", "danger")
                return render_template("auth/login.html")

            if user.check_password(password):
                user.register_successful_login()
                db.session.commit()
                login_user(user)
                if user.must_change_password:
                    return redirect(url_for("auth.change_password"))
                return redirect(url_for("dashboard.home"))

            user.register_failed_login()
            db.session.commit()

        flash("Invalid login ID or password.", "danger")

    return render_template("auth/login.html")


@auth_bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")

        if not current_user.check_password(current):
            flash("Current password is incorrect.", "danger")
        elif new != confirm:
            flash("New passwords do not match.", "danger")
        elif new == current:
            flash("New password must be different from the current one.", "danger")
        elif password_error(new):
            flash(password_error(new), "danger")
        else:
            current_user.set_password(new)
            current_user.must_change_password = 0
            db.session.commit()
            flash("Password updated.", "success")
            return redirect(url_for("dashboard.home"))

    return render_template("auth/change_password.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))