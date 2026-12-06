import sys
from getpass import getpass

from app import create_app
from app.extensions import db
from app.models.user import User

app = create_app()
with app.app_context():
    user = User.query.filter_by(login_id=sys.argv[1]).first()
    if user is None:
        sys.exit("No such login_id")
    user.set_password(getpass("New password: "))
    user.must_change_password = 0
    user.failed_attempts = 0
    user.locked_until = None
    db.session.commit()
    print("Password updated for", user.login_id)