import secrets
import sys

from app import create_app
from app.extensions import db
from app.models.user import User

app = create_app()

with app.app_context():
    login_id = input("Login ID to reset: ").strip()
    user = User.query.filter_by(login_id=login_id).first()
    if user is None:
        sys.exit(f"No account with login ID '{login_id}'.")

    print(f"Found: {user.name} ({user.role}), status {user.status}")
    if input("Reset this password? (yes/no): ").strip().lower() != "yes":
        sys.exit("Cancelled.")

    temporary = secrets.token_urlsafe(9)
    user.set_password(temporary)
    user.must_change_password = 1
    user.failed_attempts = 0
    user.locked_until = None
    db.session.commit()

    print(f"\nPassword reset for {user.login_id}.")
    print(f"Temporary password (shown once): {temporary}")
    print("They must choose a new password at the next login.")
    if user.status != "ACTIVE":
        print(f"Note: the account is {user.status}. Reactivate it from the Users page if needed.")