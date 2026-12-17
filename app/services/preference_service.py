import json

from app.extensions import db
from app.models import UserPreference

WIDGETS = {
    "HOD": {
        "announcements": "Announcements", "upcoming": "Upcoming events",
        "stats": "Department numbers", "manage": "Manage links",
    },
    "CLASS_TEACHER": {
        "announcements": "Announcements", "upcoming": "Upcoming events",
        "stats": "Teaching numbers", "actions": "Quick actions", "classes": "My classes",
    },
    "LECTURER": {
        "announcements": "Announcements", "upcoming": "Upcoming events",
        "stats": "Teaching numbers", "actions": "Quick actions", "classes": "My classes",
    },
    "STUDENT": {
        "announcements": "Announcements",
        "upcoming": "Upcoming events",
        "goals": "Study goals",
        "stats": "Attendance, CGPA and status",
        "record": "My record links",
    },
}


def _ensure_table():
    bind = db.session.get_bind(mapper=UserPreference.__mapper__)
    UserPreference.__table__.create(bind=bind, checkfirst=True)


def get_layout(user):
    _ensure_table()
    allowed = list(WIDGETS.get(user.role, {}))
    row = db.session.get(UserPreference, user.id)
    try:
        data = json.loads(row.layout) if row else {}
    except ValueError:
        data = {}
    order = [k for k in data.get("order", []) if k in allowed]
    order += [k for k in allowed if k not in order]
    hidden = {k for k in data.get("hidden", []) if k in allowed}
    return order, hidden


def save_layout(user, shown, positions):
    _ensure_table()
    allowed = list(WIDGETS.get(user.role, {}))
    order = sorted(allowed, key=lambda k: (positions.get(k) or 99, allowed.index(k)))
    row = db.session.get(UserPreference, user.id)
    if row is None:
        row = UserPreference(user_id=user.id)
        db.session.add(row)
    row.layout = json.dumps(
        {"order": order, "hidden": [k for k in allowed if k not in shown]}
    )
    db.session.commit()