from datetime import timedelta, timezone

from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import ClassGroup, Student, TeachingAssignment
from app.models.messaging import GroupMember, Message, MessageGroup, DirectConversationPreference, utcnow
from app.models.user import User

STAFF = {"HOD", "CLASS_TEACHER", "LECTURER"}
MAX_LEN = 2000
MAX_MEMBERS = 200
IST = timezone(timedelta(hours=5, minutes=30))


def ist_text(value):
    if value is None:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(IST).strftime("%d %b, %I:%M %p")


# ---------- who belongs where ----------

def staff_class_ids(user):
    ids = {
        a.class_group_id
        for a in TeachingAssignment.query.filter_by(lecturer_id=user.id, is_active=True)
    }
    ids |= {c.id for c in ClassGroup.query.filter_by(class_teacher_id=user.id, is_active=True)}
    return ids


def student_class_id(user):
    student = Student.query.filter_by(user_id=user.id).first()
    return student.class_group_id if student else None


def class_students(class_id):
    return (
        Student.query.join(User, Student.user_id == User.id)
        .filter(Student.class_group_id == class_id, User.status == "ACTIVE")
        .order_by(Student.register_no)
        .all()
    )


def class_staff_users(class_id):
    """Class teacher, lecturers assigned to the class, and every HOD."""
    ids = {
        a.lecturer_id
        for a in TeachingAssignment.query.filter_by(class_group_id=class_id, is_active=True)
    }
    group = db.session.get(ClassGroup, class_id)
    if group is not None and group.class_teacher_id:
        ids.add(group.class_teacher_id)
    ids |= {u.id for u in User.query.filter_by(role="HOD", status="ACTIVE")}
    if not ids:
        return []
    return (
        User.query.filter(User.id.in_(ids), User.status == "ACTIVE")
        .order_by(User.role, User.name)
        .all()
    )


def allowed_recipients(user):
    """The single source of truth for who this user may start a message with."""
    if user.role == "STUDENT":
        class_id = student_class_id(user)
        return class_staff_users(class_id) if class_id else []
    if user.role == "HOD":
        return (
            User.query.filter(User.status == "ACTIVE", User.id != user.id)
            .order_by(User.role, User.name)
            .all()
        )
    staff = (
        User.query.filter(
            User.status == "ACTIVE", User.role.in_(STAFF), User.id != user.id
        ).all()
    )
    students = []
    class_ids = staff_class_ids(user)
    if class_ids:
        students = [
            s.user
            for s in Student.query.join(User, Student.user_id == User.id)
            .filter(Student.class_group_id.in_(class_ids), User.status == "ACTIVE")
            .all()
        ]
    return sorted(staff + students, key=lambda u: (u.role, u.name))


def can_message(sender, recipient):
    if sender.id == recipient.id or recipient.status != "ACTIVE":
        return False
    if sender.role == "HOD":
        return True
    return recipient.id in {u.id for u in allowed_recipients(sender)}


# ---------- groups ----------

def is_member(user, group):
    if not group.is_active:
        return False
    if group.group_type == "CLASS":
        if user.role == "STUDENT":
            return student_class_id(user) == group.class_group_id
        if user.role == "HOD":
            return True
        return group.class_group_id in staff_class_ids(user)
    return (
        GroupMember.query.filter_by(group_id=group.id, user_id=user.id).first() is not None
    )


def can_post(user, group):
    if not is_member(user, group):
        return False
    return group.group_type == "CUSTOM" or user.role != "STUDENT"


def group_members(group):
    if group.group_type == "CLASS":
        students = [s.user for s in class_students(group.class_group_id)]
        return class_staff_users(group.class_group_id) + students
    return (
        User.query.join(GroupMember, GroupMember.user_id == User.id)
        .filter(GroupMember.group_id == group.id, User.status == "ACTIVE")
        .order_by(User.role, User.name)
        .all()
    )


def ensure_class_group(class_group):
    group = MessageGroup.query.filter_by(
        group_type="CLASS", class_group_id=class_group.id
    ).first()
    if group is not None:
        return group
    creator_id = class_group.class_teacher_id
    if not creator_id:
        hod = User.query.filter_by(role="HOD", status="ACTIVE").order_by(User.id).first()
        creator_id = hod.id if hod else None
    if not creator_id:
        return None
    group = MessageGroup(
        name=class_group.label[:120],
        group_type="CLASS",
        class_group_id=class_group.id,
        created_by=creator_id,
    )
    db.session.add(group)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        group = MessageGroup.query.filter_by(
            group_type="CLASS", class_group_id=class_group.id
        ).first()
    return group


def my_groups(user):
    if user.role == "STUDENT":
        cid = student_class_id(user)
        class_ids = {cid} if cid else set()
    elif user.role == "HOD":
        class_ids = {c.id for c in ClassGroup.query.filter_by(is_active=True)}
    else:
        class_ids = staff_class_ids(user)

    groups = []
    if class_ids:
        classes = ClassGroup.query.filter(
            ClassGroup.id.in_(class_ids), ClassGroup.is_active.is_(True)
        ).all()
        for cg in classes:
            group = ensure_class_group(cg)
            if group is not None and group.is_active:
                groups.append(group)

    custom = (
        MessageGroup.query.join(GroupMember, GroupMember.group_id == MessageGroup.id)
        .filter(
            GroupMember.user_id == user.id,
            MessageGroup.group_type == "CUSTOM",
            MessageGroup.is_active.is_(True),
        )
        .order_by(MessageGroup.created_at.desc())
        .all()
    )
    return groups + custom


def create_custom_group(creator, name, member_ids):
    if creator.role not in STAFF:
        raise PermissionError("Only staff can create groups.")
    name = (name or "").strip()
    if not name or len(name) > 120:
        raise ValueError("Group name is required (maximum 120 characters).")
    requested = set(member_ids)
    if not requested:
        raise ValueError("Choose at least one member.")
    if len(requested) > MAX_MEMBERS:
        raise ValueError(f"A group can have at most {MAX_MEMBERS} members.")
    allowed = {u.id for u in allowed_recipients(creator)}
    if not requested <= allowed:
        raise ValueError("One or more selected people are not allowed in this group.")

    group = MessageGroup(name=name, group_type="CUSTOM", created_by=creator.id)
    db.session.add(group)
    db.session.flush()
    for uid in requested | {creator.id}:
        db.session.add(GroupMember(group_id=group.id, user_id=uid))
    db.session.commit()
    return group


# ---------- sending ----------

def clean_body(text):
    text = (text or "").strip()
    if not text or len(text) > MAX_LEN:
        raise ValueError(f"Message must be 1 to {MAX_LEN} characters.")
    return text


def send_direct(sender, recipient, body):
    if not can_message(sender, recipient):
        raise PermissionError("You cannot message this person.")
    msg = Message(sender_id=sender.id, recipient_id=recipient.id, body=clean_body(body))
    db.session.add(msg)
    db.session.commit()
    return msg


def send_group(sender, group, body):
    if not can_post(sender, group):
        raise PermissionError("You cannot post in this group.")
    msg = Message(sender_id=sender.id, group_id=group.id, body=clean_body(body))
    db.session.add(msg)
    db.session.commit()
    return msg


# ---------- reading ----------

def unread_count(user):
    query = Message.query.filter(Message.recipient_id == user.id, Message.read_at.is_(None))
    prefs = DirectConversationPreference.query.filter_by(user_id=user.id).all()
    for pref in prefs:
        if pref.cleared_at is not None:
            query = query.filter(~and_(Message.sender_id == pref.other_user_id, Message.created_at <= pref.cleared_at))
    return query.count()


def _conversation_preference(user, other_id):
    return DirectConversationPreference.query.filter_by(user_id=user.id, other_user_id=other_id).first()


def conversations(user, archived=False):
    msgs = (
        Message.query.filter(
            Message.group_id.is_(None),
            or_(Message.sender_id == user.id, Message.recipient_id == user.id),
        )
        .order_by(Message.created_at.desc())
        .limit(1000)
        .all()
    )
    seen = {}
    for m in msgs:
        other_id = m.recipient_id if m.sender_id == user.id else m.sender_id
        pref = _conversation_preference(user, other_id)
        if pref and pref.cleared_at and m.created_at <= pref.cleared_at:
            continue
        entry = seen.setdefault(other_id, {"last": m, "unread": 0, "pref": pref})
        if m.recipient_id == user.id and m.read_at is None:
            entry["unread"] += 1
    if not seen:
        return []
    users = {u.id: u for u in User.query.filter(User.id.in_(list(seen))).all()}
    rows = []
    for i, e in seen.items():
        pref = e["pref"]
        is_archived = bool(pref and pref.archived_at and e["last"].created_at <= pref.archived_at)
        if is_archived != archived or i not in users:
            continue
        rows.append({"user": users[i], "last": e["last"], "unread": e["unread"],
                     "when": ist_text(e["last"].created_at), "archived": is_archived})
    return rows


def has_history(user, other):
    return (
        Message.query.filter(
            Message.group_id.is_(None),
            or_(
                and_(Message.sender_id == user.id, Message.recipient_id == other.id),
                and_(Message.sender_id == other.id, Message.recipient_id == user.id),
            ),
        ).first()
        is not None
    )


def set_conversation_archived(user, other, archived=True):
    pref = _conversation_preference(user, other.id)
    if pref is None:
        pref = DirectConversationPreference(user_id=user.id, other_user_id=other.id)
        db.session.add(pref)
    pref.archived_at = utcnow() if archived else None
    pref.updated_at = utcnow()
    db.session.commit()
    return pref


def clear_conversation_for_user(user, other):
    pref = _conversation_preference(user, other.id)
    if pref is None:
        pref = DirectConversationPreference(user_id=user.id, other_user_id=other.id)
        db.session.add(pref)
    pref.cleared_at = utcnow()
    pref.archived_at = None
    pref.updated_at = utcnow()
    db.session.commit()
    return pref


def thread(user, other, limit=100):
    query = Message.query.filter(
        Message.group_id.is_(None),
        or_(
            and_(Message.sender_id == user.id, Message.recipient_id == other.id),
            and_(Message.sender_id == other.id, Message.recipient_id == user.id),
        ),
    )
    pref = _conversation_preference(user, other.id)
    if pref is not None and pref.cleared_at is not None:
        query = query.filter(Message.created_at > pref.cleared_at)
    rows = (
        query
        .order_by(Message.created_at.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    now = utcnow()
    changed = False
    for m in rows:
        if m.recipient_id == user.id and m.read_at is None:
            m.read_at = now
            changed = True
    if changed:
        db.session.commit()
    return rows


def group_messages(group, limit=100):
    rows = (
        Message.query.filter_by(group_id=group.id)
        .order_by(Message.created_at.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    return rows


def view_rows(items, user):
    return [
        {
            "mine": m.sender_id == user.id,
            "name": m.sender.name,
            "body": m.body,
            "when": ist_text(m.created_at),
            "seen": m.read_at is not None,
        }
        for m in items
    ]