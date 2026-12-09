from getpass import getpass

from app.extensions import db
from app.models.user import User

login = input("Login id: ").strip()
user = User.query.filter_by(login_id=login).first()
if not user:
    print("No such user")
else:
    user.set_password(getpass("New password: "))
    user.must_change_password = 0
    cleared = []
    for name, col in User.__table__.columns.items():
        low = name.lower()
        if "failed" in low or "attempt" in low:
            setattr(user, name, 0)
            cleared.append(name)
        elif "locked" in low:
            setattr(user, name, False if isinstance(col.type, db.Boolean) else None)
            cleared.append(name)
    db.session.commit()
    print("Password updated for", user.login_id, "| cleared:", cleared)