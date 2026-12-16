
import re
from flask import Blueprint, flash, render_template, request
from sqlalchemy.exc import IntegrityError
from app.platform.provisioning import provision_college

college_registration_bp = Blueprint(
    "college_registration", __name__, url_prefix="/college"
)


@college_registration_bp.route("/register", methods=["GET", "POST"])
def register_college():
    if request.method == "POST":
        college_name = request.form.get("college_name", "").strip()
        principal_name = request.form.get("admin_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        login_id = request.form.get("login_id", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not all([college_name, principal_name, email, login_id, password, confirm]):
            flash("Please complete all fields.", "danger")
        elif len(college_name) < 3 or len(principal_name) < 2:
            flash("Enter valid college and Principal names.", "danger")
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            flash("Enter a valid email address.", "danger")
        elif len(password) < 10 or not any(c.isupper() for c in password) or not any(c.islower() for c in password) or not any(c.isdigit() for c in password) or not any(not c.isalnum() for c in password):
            flash("Password must be 10+ characters with uppercase, lowercase, number and symbol.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        else:
            try:
                result = provision_college(
                    college_name,
                    login_id,
                    principal_name,
                    email,
                    password
                )
                return render_template(
                    "registration/college_created.html",
                    college_name=college_name,
                    principal_name=principal_name,
                    college_code=result["college_code"],
                    login_id=login_id
                )
            except IntegrityError:
                flash("That login ID or email is already in use.", "danger")
            except Exception:
                flash("College registration failed. Please try again.", "danger")

    return render_template("registration/college_register.html", form=request.form)
