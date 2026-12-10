from datetime import datetime
from app.extensions import db
from app.models.messaging import Message, MessageGroup, GroupMember

STAFF = {"HOD", "CLASS_TEACHER", "LECTURER"}
MAX_LEN = 2000


def can_message(sender, recipient):
    if sender.id == recipient.id or recipient.status != "ACTIVE":
        return False
    if sender.role in STAFF:
        return True
    # students may message staff only, never other students
    return sender.role == "STUDENT" and recipient.role in STAFF


def is_member(user, group):
    return GroupMember.query.filter_by(group_id=group.id, user_id=user.id).first() is not None


def clean_body(text):
    text = (text or "").strip()
    if not text or len(text) > MAX_LEN:
        raise ValueError(f"Message must be 1 to {MAX_LEN} characters.")
    return text


def send_direct(sender, recipient, body):
    if not can_message(sender, recipient):
        raise PermissionError("You cannot message this user.")
    msg = Message(sender_id=sender.id, recipient_id=recipient.id, body=clean_body(body))
    db.session.add(msg)
    db.session.commit()
    return msg


def send_group(sender, group, body):
    if not group.is_active or not is_member(sender, group):
        raise PermissionError("You are not a member of this group.")
    msg = Message(sender_id=sender.id, group_id=group.id, body=clean_body(body))
    db.session.add(msg)
    db.session.commit()
    return msg


def create_group(creator, name, member_ids, group_type="CUSTOM"):
    if creator.role not in STAFF:
        raise PermissionError("Only staff can create groups.")
    group = MessageGroup(name=name.strip()[:120], group_type=group_type, created_by=creator.id)
    db.session.add(group)
    db.session.flush()
    for uid in set(member_ids) | {creator.id}:
        db.session.add(GroupMember(group_id=group.id, user_id=uid))
    db.session.commit()
    return group


def mark_read(message, user):
    if message.recipient_id == user.id and message.read_at is None:
        message.read_at = datetime.utcnow()
        db.session.commit()