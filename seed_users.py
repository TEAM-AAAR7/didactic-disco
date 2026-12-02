from app import create_app
from app.extensions import db
from app.models.user import User

app = create_app()

with app.app_context():
    users = [
        {
            "login_id": "hod1",
            "name": "Test HOD",
            "email": "hod@test.com",
            "role": "HOD",
            "password": "Test@12345"
        },
        {
            "login_id": "teacher1",
            "name": "Test Class Teacher",
            "email": "teacher@test.com",
            "role": "CLASS_TEACHER",
            "password": "Test@12345"
        },
        {
            "login_id": "lecturer1",
            "name": "Test Lecturer",
            "email": "lecturer@test.com",
            "role": "LECTURER",
            "password": "Test@12345"
        },
        {
            "login_id": "student1",
            "name": "Test Student",
            "email": "student@test.com",
            "role": "STUDENT",
            "password": "Test@12345"
        }
    ]

    for data in users:
        existing = User.query.filter_by(login_id=data["login_id"]).first()

        if existing:
            print(f"User already exists: {data['login_id']}")
            continue

        user = User(
            login_id=data["login_id"],
            name=data["name"],
            email=data["email"],
            role=data["role"]
        )

        user.set_password(data["password"])
        db.session.add(user)

    db.session.commit()
    print("Test users created successfully")