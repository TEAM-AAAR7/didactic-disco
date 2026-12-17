import json

from app.extensions import db
from app.models import UserPreference

WIDGETS = {
    "PRINCIPAL": {
        "college": "Institution card", "metrics": "Institution numbers",
        "overview": "Institution overview",
    },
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
        "assignments": "Pending assignments",
    },
}


# box -> (allowed choices, default). 0 means "All".
COUNTS = {
    "announcements": ((3, 5, 10), 3),
        "upcoming": ((3, 5, 10), 5),
    "goals": ((3, 5, 10), 3),
    "assignments": ((3, 5, 10), 3),
    "classes": ((3, 5, 10, 0), 0),
}


def get_counts(user):
    _ensure_table()
    row = db.session.get(UserPreference, user.id)
    try:
        saved = json.loads(row.layout).get("counts", {}) if row else {}
    except ValueError:
        saved = {}
    result = {}
    for key in WIDGETS.get(user.role, {}):
        if key in COUNTS:
            choices, default = COUNTS[key]
            value = saved.get(key)
            result[key] = value if value in choices else default
    return result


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


def save_layout(user, shown, positions, counts=None):
    _ensure_table()
    allowed = list(WIDGETS.get(user.role, {}))
    order = sorted(allowed, key=lambda k: (positions.get(k) or 99, allowed.index(k)))
    row = db.session.get(UserPreference, user.id)
    if row is None:
        row = UserPreference(user_id=user.id)
        db.session.add(row)
    row.layout = json.dumps(
        {"order": order, "hidden": [k for k in allowed if k not in shown],
         "counts": counts or {}}
    )
    db.session.commit()