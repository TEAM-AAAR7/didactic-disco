from datetime import datetime, timezone

from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    Announcement,
    AnnouncementRead,
    PersonalAnnouncementArchive,
    ClassGroup,
    Student,
    TeachingAssignment,
)
from app.models.user import User


def visible_announcements(user, archived=False):
    archived_ids = db.session.query(PersonalAnnouncementArchive.announcement_id).filter_by(user_id=user.id)
    query = Announcement.query.filter(Announcement.is_active.is_(True))
    if archived:
        query = query.filter(Announcement.id.in_(archived_ids))
    else:
        query = query.filter(~Announcement.id.in_(archived_ids))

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


def mark_read(user, ids):
    """Record that this user has seen these announcements."""
    if not ids:
        return
    now = datetime.now(timezone.utc)
    for announcement_id in ids:
        db.session.add(
            AnnouncementRead(announcement_id=announcement_id, user_id=user.id, read_at=now)
        )
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()


def audience_users(announcement):
    """Everyone an announcement was meant for (the author is left out)."""
    query = User.query.filter(User.status == "ACTIVE", User.id != announcement.created_by)
    if announcement.audience == "STUDENTS":
        query = query.filter(User.role == "STUDENT")
    elif announcement.audience == "STAFF":
        query = query.filter(User.role != "STUDENT")
    elif announcement.audience == "CLASS":
        query = query.join(Student, Student.user_id == User.id).filter(
            Student.class_group_id == announcement.class_group_id
        )
    return query.order_by(User.role, User.name).all()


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