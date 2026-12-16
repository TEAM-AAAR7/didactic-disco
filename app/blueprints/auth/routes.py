import re
import secrets
from pathlib import Path

from flask import (
    Blueprint, abort, current_app, flash, redirect, render_template,
    request, send_file, session, url_for,
)
from flask_login import login_user, logout_user, login_required, current_user
from app.extensions import db
from app.models import Student
from app.models.user import User

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHOTO_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
PHOTO_MAX_BYTES = 1 * 1024 * 1024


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


def photo_directory():
    path = Path(current_app.instance_path) / "profile_photos"
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_photo(user, upload):
    extension = upload.filename.rsplit(".", 1)[-1].lower() if "." in upload.filename else ""
    if extension not in PHOTO_EXTENSIONS:
        return None, "Photo must be a PNG, JPG, JPEG or WEBP image."
    data = upload.read(PHOTO_MAX_BYTES + 1)
    if len(data) > PHOTO_MAX_BYTES:
        return None, "Photo must be 1 MB or smaller."
    stored_name = f"u{user.id}_{secrets.token_hex(12)}.{extension}"
    (photo_directory() / stored_name).write_bytes(data)
    return stored_name, None


def delete_photo_file(name):
    if not name:
        return
    path = photo_directory() / name
    if path.is_file():
        path.unlink()


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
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
        if not current_user.must_change_password and not current_user.check_password(current_password):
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


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    student = None
    if current_user.role == "STUDENT":
        student = Student.query.filter_by(user_id=current_user.id).first()

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        theme = request.form.get("theme", "light")
        remove_photo = request.form.get("remove_photo") == "1"
        upload = request.files.get("photo")

        error = None
        if not EMAIL_RE.match(email) or len(email) > 120:
            error = "Enter a valid email address."
        elif User.query.filter(User.email == email, User.id != current_user.id).first():
            error = "That email is already used by another account."
        elif theme not in ("light", "dark"):
            error = "Choose a valid theme."

        stored_name = None
        if error is None and upload and upload.filename:
            stored_name, error = save_photo(current_user, upload)

        if error:
            flash(error, "danger")
        else:
            current_user.email = email
            current_user.theme = theme
            if stored_name:
                delete_photo_file(current_user.photo_filename)
                current_user.photo_filename = stored_name
            elif remove_photo:
                delete_photo_file(current_user.photo_filename)
                current_user.photo_filename = None
            db.session.commit()
            flash("Profile updated.", "success")
            return redirect(url_for("auth.profile"))

    return render_template("auth/profile.html", student=student)


@auth_bp.route("/profile/photo")
@login_required
def profile_photo():
    name = current_user.photo_filename
    if not name:
        abort(404)
    path = photo_directory() / name
    if not path.is_file():
        abort(404)
    return send_file(path)


@auth_bp.route("/theme", methods=["POST"])
@login_required
def set_theme():
    data = request.get_json(silent=True) or {}
    theme = data.get("theme")
    if theme not in ("light", "dark"):
        return {"ok": False}, 400
    current_user.theme = theme
    db.session.commit()
    return {"ok": True}


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    session.pop("college_code", None)
    return redirect(url_for("auth.login"))