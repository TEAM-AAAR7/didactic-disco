import getpass
import re
import sys

from email_validator import EmailNotValidError, validate_email

from app import create_app
from app.extensions import db
from app.models.user import User

app = create_app()

LOGIN_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")


def password_problem(pw):
    if len(pw) < 10:
        return "Use at least 10 characters."
    if not re.search(r"[a-z]", pw):
        return "Add a lowercase letter."
    if not re.search(r"[A-Z]", pw):
        return "Add an uppercase letter."
    if not re.search(r"\d", pw):
        return "Add a digit."
    if not re.search(r"[^A-Za-z0-9]", pw):
        return "Add a symbol such as @ # ! %."
    return None


def ask_login():
    while True:
        value = input("Login ID (3-30 letters, digits, . _ -): ").strip()
        if LOGIN_RE.match(value):
            return value
        print("  Invalid login ID.")


def ask_name():
    while True:
        value = input("Full name: ").strip()
        if 2 <= len(value) <= 100:
            return value
        print("  Name must be 2-100 characters.")


def ask_email():
    while True:
        value = input("Email: ").strip()
        try:
            return validate_email(value, check_deliverability=False).normalized
        except EmailNotValidError as exc:
            print(f"  Invalid email: {exc}")


def ask_password():
    while True:
        pw = getpass.getpass("Password (hidden): ")
        problem = password_problem(pw)
        if problem:
            print(f"  {problem}")
            continue
        if getpass.getpass("Confirm password: ") != pw:
            print("  Passwords do not match.")
            continue
        return pw


with app.app_context():
    if User.query.filter_by(role="HOD").first():
        answer = input("An HOD already exists. Create another? (yes/no): ").strip().lower()
        if answer != "yes":
            sys.exit("Cancelled.")

    login_id = ask_login()
    if User.query.filter_by(login_id=login_id).first():
        sys.exit(f"Login ID '{login_id}' already exists.")

    name = ask_name()
    email = ask_email()
    if User.query.filter_by(email=email).first():
        sys.exit("That email is already used by another account.")

    password = ask_password()

    user = User(login_id=login_id, name=name, email=email, role="HOD", status="ACTIVE")
    user.set_password(password)
    user.must_change_password = 0
    db.session.add(user)
    db.session.commit()
    print(f"\nHOD account '{login_id}' created. You can log in now.")