
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, g
from flask_login import login_user, logout_user, login_required, current_user
from app.extensions import db
from app.models.user import User

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def password_error(password):
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not any(char.isupper() for char in password):
        return "Password must contain at least one uppercase letter."
    if not any(char.islower() for char in password):
        return "Password must contain at least one lowercase letter."
    if not any(char.isdigit() for char in password):
        return "Password must contain at least one number."
    return None


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if not getattr(g, "college", None):
            flash("Invalid college code. Please check and try again.", "danger")
            return render_template("auth/login.html")

        login_id = request.form.get("login_id", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(login_id=login_id).first()

        if user and user.status == "ACTIVE":
            if user.is_locked():
                flash("Account temporarily locked. Try again later.", "danger")
                return render_template("auth/login.html")

            if user.check_password(password):
                user.register_successful_login()
                db.session.commit()
                session["college_code"] = g.college["college_code"]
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
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not current_user.check_password(current_password):
            flash("Current password is incorrect.", "danger")
        elif error := password_error(new_password):
            flash(error, "danger")
        elif new_password != confirm_password:
            flash("Passwords do not match.", "danger")
        else:
            current_user.set_password(new_password)
            current_user.must_change_password = 0
            db.session.commit()
            flash("Password changed successfully.", "success")
            return redirect(url_for("dashboard.home"))

    return render_template("auth/change_password.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    session.pop("college_code", None)
    return redirect(url_for("auth.login"))
