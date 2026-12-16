from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


AUDIENCES = ("ALL", "STUDENTS", "STAFF", "CLASS")


class Announcement(db.Model):
    __tablename__ = "announcements"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    body = db.Column(db.Text, nullable=False)
    audience = db.Column(db.String(10), nullable=False)
    class_group_id = db.Column(db.Integer, db.ForeignKey("class_groups.id"), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    author = db.relationship("User", foreign_keys=[created_by])
    class_group = db.relationship("ClassGroup")


class AnnouncementRead(db.Model):
    __tablename__ = "announcement_reads"
    __table_args__ = (
        db.UniqueConstraint("announcement_id", "user_id", name="uq_announcement_read"),
    )

    id = db.Column(db.Integer, primary_key=True)
    announcement_id = db.Column(db.Integer, db.ForeignKey("announcements.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    read_at = db.Column(db.DateTime(timezone=True), nullable=True, default=utcnow)

class PersonalAnnouncementArchive(db.Model):
    """Hides an announcement for one user without changing its global status."""
    __tablename__ = "personal_announcement_archives"
    __table_args__ = (db.UniqueConstraint("announcement_id", "user_id", name="uq_personal_announcement_archive"),)

    id = db.Column(db.Integer, primary_key=True)
    announcement_id = db.Column(db.Integer, db.ForeignKey("announcements.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    archived_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
