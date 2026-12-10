"""Create missing team students in class 1. Skips existing register numbers."""
import getpass
import re

from app import create_app
from app.extensions import db
from app.models import ClassGroup, Student, User

TEAM = [("S. Ragavan", None), ("S. Ajay", None), ("S. Ahmed", "25500169")]
CLASS_ID = 1


def main():
    app = create_app()
    with app.app_context():
        cls = db.session.get(ClassGroup, CLASS_ID)
        if cls is None:
            raise SystemExit("Class 1 not found")
        print("Class:", cls.label)

        pw = getpass.getpass("Temporary password (min 8 chars): ")
        if len(pw) < 8 or pw != getpass.getpass("Repeat: "):
            raise SystemExit("Password too short or does not match")

        created = 0
        for name, reg in TEAM:
            if reg is None:
                reg = input(f"Register number for {name} (8 digits): ").strip()
            if not re.fullmatch(r"\d{8}", reg):
                print(f"skip {name}: invalid register number")
                continue
            if User.query.filter_by(login_id=reg).first() or \
               Student.query.filter_by(register_no=reg).first():
                print(f"skip {name} ({reg}): already exists")
                continue
            user = User(
                login_id=reg,
                name=name,
                email=f"{reg}@arete.local",
                role="STUDENT",
                status="ACTIVE",
                must_change_password=True,
            )
            user.set_password(pw)
            db.session.add(user)
            db.session.flush()
            db.session.add(Student(user_id=user.id, register_no=reg, class_group_id=CLASS_ID))
            created += 1
            print(f"created {name} ({reg})")
        db.session.commit()
        print(f"done, {created} created")


if __name__ == "__main__":
    main()