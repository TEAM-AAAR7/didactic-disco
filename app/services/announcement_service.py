from sqlalchemy import and_, or_

from app.extensions import db
from app.models import (
    Announcement,
    AnnouncementRead,
    ClassGroup,
    Student,
    TeachingAssignment,
)


def visible_announcements(user):
    query = Announcement.query.filter_by(is_active=True)
    if user.role == "STUDENT":
        student = Student.query.filter_by(user_id=user.id).first()
        class_id = student.class_group_id if student else -1
        query = query.filter(
            or_(
                Announcement.audience.in_(("ALL", "STUDENTS")),
                and_(Announcement.audience == "CLASS", Announcement.class_group_id == class_id),
            )
        )
    elif user.role != "HOD":
        query = query.filter(
            or_(
                Announcement.audience.in_(("ALL", "STAFF")),
                Announcement.created_by == user.id,
            )
        )
    return query.order_by(Announcement.created_at.desc())


def unread_ids(user):
    read = db.session.query(AnnouncementRead.announcement_id).filter_by(user_id=user.id)
    return {a.id for a in visible_announcements(user).filter(~Announcement.id.in_(read)).all()}


def unread_count(user):
    return len(unread_ids(user))


def postable_classes(user):
    if user.role == "HOD":
        return (
            ClassGroup.query.filter_by(is_active=True)
            .order_by(ClassGroup.batch.desc(), ClassGroup.semester)
            .all()
        )
    ids = {
        a.class_group_id
        for a in TeachingAssignment.query.filter_by(lecturer_id=user.id, is_active=True)
    }
    ids |= {c.id for c in ClassGroup.query.filter_by(class_teacher_id=user.id, is_active=True)}
    if not ids:
        return []
    return ClassGroup.query.filter(ClassGroup.id.in_(ids), ClassGroup.is_active.is_(True)).all()