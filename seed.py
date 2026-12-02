from app import create_app
from app.extensions import db
from app.models.user import User

app = create_app()

USERS = [
    ("hod001", "Head of Department", "hod@example.com", "HOD"),
    ("stu001", "Test Student", "stu001@example.com", "STUDENT"),
]

with app.app_context():
    for login_id, name, email, role in USERS:
        if User.query.filter_by(login_id=login_id).first():
            print(f"{login_id} already exists.")
            continue
        user = User(
            login_id=login_id,
            name=name,
            email=email,
            role=role,
            status="ACTIVE",
        )
        user.set_password("ChangeMe@123")
        db.session.add(user)
        db.session.commit()
        print(f"Created {login_id}")