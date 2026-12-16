from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class MessageGroup(db.Model):
    __tablename__ = "message_groups"
    __table_args__ = (
        db.UniqueConstraint("group_type", "class_group_id", name="uq_group_type_class"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    group_type = db.Column(db.String(10), nullable=False, default="CUSTOM")  # CLASS or CUSTOM
    class_group_id = db.Column(db.Integer, db.ForeignKey("class_groups.id"), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    class_group = db.relationship("ClassGroup")
    creator = db.relationship("User", foreign_keys=[created_by])
    members = db.relationship("GroupMember", back_populates="group")


class GroupMember(db.Model):
    """Used for CUSTOM groups only. Class group membership is worked out live."""

    __tablename__ = "group_members"
    __table_args__ = (db.UniqueConstraint("group_id", "user_id", name="uq_group_user"),)

    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("message_groups.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    joined_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    group = db.relationship("MessageGroup", back_populates="members")
    user = db.relationship("User")


class Message(db.Model):
    __tablename__ = "messages"
    __table_args__ = (
        db.CheckConstraint(
            "(recipient_id IS NOT NULL AND group_id IS NULL) OR "
            "(recipient_id IS NULL AND group_id IS NOT NULL)",
            name="ck_message_target",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    group_id = db.Column(db.Integer, db.ForeignKey("message_groups.id"), nullable=True, index=True)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    read_at = db.Column(db.DateTime(timezone=True), nullable=True)

    sender = db.relationship("User", foreign_keys=[sender_id])
    recipient = db.relationship("User", foreign_keys=[recipient_id])
    group = db.relationship("MessageGroup")

class DirectConversationPreference(db.Model):
    """Per-user visibility settings for a direct conversation; messages are never deleted."""
    __tablename__ = "direct_conversation_preferences"
    __table_args__ = (db.UniqueConstraint("user_id", "other_user_id", name="uq_conversation_preference"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    other_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    archived_at = db.Column(db.DateTime(timezone=True), nullable=True)
    cleared_at = db.Column(db.DateTime(timezone=True), nullable=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
