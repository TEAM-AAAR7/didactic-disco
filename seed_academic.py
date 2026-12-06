from app import create_app
from app.extensions import db
from app.models import Department, ClassGroup, Subject

app = create_app()
with app.app_context():

    if Department.query.filter_by(code="IT").first():
        print("Already seeded.")
    else:
        it = Department(code="IT", name="Information Technology")
        db.session.add(it)
        db.session.flush()

        db.session.add(ClassGroup(department_id=it.id, batch="2023-2026", semester=5, section="A"))
        db.session.add(Subject(department_id=it.id, code="IT501", name="Python Programming", semester=5, credits=4))
        db.session.add(Subject(department_id=it.id, code="IT502", name="Web Technologies", semester=5, credits=4))
        db.session.commit()
        print("Seeded.")