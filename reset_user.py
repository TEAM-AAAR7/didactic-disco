from getpass import getpass

from run import app
from app.extensions import db
from app.models.user import User

with app.app_context():
    user = User.query.filter_by(login_id=input("Login ID: ").strip()).first()
    if not user:
        print("No such user")
    else:
        user.set_password(getpass("New password (hidden while typing): "))
        user.must_change_password = 0
        user.failed_attempts = 0
        user.locked_until = None
        db.session.commit()
        print("Password updated for", user.login_id)