from datetime import datetime
from app.extensions import db


class MessageGroup(db.Model):
    __tablename__ = "message_groups"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    group_type = db.Column(db.String(20), default="CUSTOM", nullable=False)  # CLASS / SUBJECT / CUSTOM
    class_group_id = db.Column(db.Integer)  # optional link to a class, no FK to stay loosely coupled
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    members = db.relationship("GroupMember", backref="group", cascade="all, delete-orphan")


class GroupMember(db.Model):
    __tablename__ = "group_members"
    __table_args__ = (db.UniqueConstraint("group_id", "user_id", name="uq_group_user"),)

    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("message_groups.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    joined_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship("User")


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey("users.id"))   # direct message
    group_id = db.Column(db.Integer, db.ForeignKey("message_groups.id"))  # group message
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    read_at = db.Column(db.DateTime)

    sender = db.relationship("User", foreign_keys=[sender_id])
    recipient = db.relationship("User", foreign_keys=[recipient_id])
    group = db.relationship("MessageGroup")

    __table_args__ = (
        db.CheckConstraint(
            "(recipient_id IS NOT NULL AND group_id IS NULL) OR "
            "(recipient_id IS NULL AND group_id IS NOT NULL)",
            name="ck_message_target",
        ),
    )