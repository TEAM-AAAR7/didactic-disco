from app import create_app
from app.extensions import db
from app.models import ClassGroup, Subject, TeachingAssignment
from app.models.user import User

app = create_app()

with app.app_context():
    cls = db.session.get(ClassGroup, 1)
    if cls is None:
        raise SystemExit("ClassGroup 1 not found. Run seed_academic.py first.")

    subjects = Subject.query.filter_by(semester=cls.semester, is_active=True).all()

    if len(subjects) < 3:
        for code, name in [
            ("ITS501", "Web Technology"),
            ("ITS502", "Database Management"),
            ("ITS503", "Python Programming"),
        ]:
            if not Subject.query.filter_by(code=code).first():
                db.session.add(
                    Subject(
                        department_id=cls.department_id,
                        code=code,
                        name=name,
                        semester=cls.semester,
                        credits=3,
                    )
                )
        db.session.commit()
        subjects = Subject.query.filter_by(semester=cls.semester, is_active=True).all()

    for i, login in enumerate(["lec1", "teacher1", "ajay9", "lecturer1"]):
        user = User.query.filter_by(login_id=login).first()
        if user is None:
            print(f"Skipped missing user: {login}")
            continue
        subject = subjects[i % len(subjects)]
        exists = TeachingAssignment.query.filter_by(
            lecturer_id=user.id, subject_id=subject.id, class_group_id=cls.id
        ).first()
        if not exists:
            db.session.add(
                TeachingAssignment(
                    lecturer_id=user.id, subject_id=subject.id, class_group_id=cls.id
                )
            )
    db.session.commit()

    for a in TeachingAssignment.query.all():
        print(a.lecturer.login_id, "|", a.subject.code, a.subject.name, "|", a.class_group.label)