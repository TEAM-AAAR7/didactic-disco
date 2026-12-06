from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class Department(db.Model):
    __tablename__ = "departments"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(10), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    classes = db.relationship("ClassGroup", back_populates="department")
    subjects = db.relationship("Subject", back_populates="department")


class ClassGroup(db.Model):
    __tablename__ = "class_groups"
    __table_args__ = (
        db.UniqueConstraint(
            "department_id", "batch", "semester", "section", name="uq_class_group"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    department_id = db.Column(
        db.Integer, db.ForeignKey("departments.id"), nullable=False
    )
    batch = db.Column(db.String(9), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    section = db.Column(db.String(5), nullable=False, default="A")
    class_teacher_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    department = db.relationship("Department", back_populates="classes")
    class_teacher = db.relationship("User", foreign_keys=[class_teacher_id])
    students = db.relationship("Student", back_populates="class_group")

    @property
    def label(self):
        return f"{self.department.code} Sem {self.semester} - {self.section} ({self.batch})"


class Subject(db.Model):
    __tablename__ = "subjects"

    id = db.Column(db.Integer, primary_key=True)
    department_id = db.Column(
        db.Integer, db.ForeignKey("departments.id"), nullable=False
    )
    code = db.Column(db.String(15), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    credits = db.Column(db.Integer, nullable=False, default=3)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    department = db.relationship("Department", back_populates="subjects")


class Student(db.Model):
    """Academic profile, 1:1 with a User whose role is STUDENT."""

    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False
    )
    register_no = db.Column(db.String(20), unique=True, nullable=False)
    class_group_id = db.Column(
        db.Integer, db.ForeignKey("class_groups.id"), nullable=False
    )
    phone = db.Column(db.String(15))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", foreign_keys=[user_id])
    class_group = db.relationship("ClassGroup", back_populates="students")


class TeachingAssignment(db.Model):
    __tablename__ = "teaching_assignments"
    __table_args__ = (
        db.UniqueConstraint(
            "lecturer_id", "subject_id", "class_group_id", name="uq_teaching_assignment"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    lecturer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), nullable=False)
    class_group_id = db.Column(
        db.Integer, db.ForeignKey("class_groups.id"), nullable=False
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    lecturer = db.relationship("User", foreign_keys=[lecturer_id])
    subject = db.relationship("Subject")
    class_group = db.relationship("ClassGroup")