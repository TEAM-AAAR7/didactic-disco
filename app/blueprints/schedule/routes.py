from datetime import date, datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from app.models import ScheduleEvent
from app.models.schedule import KINDS
from app.services import announcement_service, schedule_service
from app.services.authorization import roles_required

schedule_bp = Blueprint("schedule", __name__, url_prefix="/schedule")

ALL_ROLES = ("HOD", "CLASS_TEACHER", "LECTURER", "STUDENT")
STAFF_ROLES = ("HOD", "CLASS_TEACHER", "LECTURER")
VIEWS = ("upcoming", "past", "archived")


@schedule_bp.app_context_processor
def helpers():
    def upcoming_events(limit=3):
        if not current_user.is_authenticated:
            return []
        return schedule_service.visible_events(current_user, "upcoming").limit(limit).all()

    return {"upcoming_events": upcoming_events}


def times_overlap(a_start, a_end, b_start, b_end):
    # A missing start time means the event lasts all day.
    if a_start is None or b_start is None:
        return True
    a_end = a_end or a_start
    b_end = b_end or b_start
    return a_start == b_start or (a_start < b_end and b_start < a_end)


def shares_students(a_audience, a_class, b_audience, b_class):
    """True when two schedule items reach at least one common student."""
    if "STAFF" in (a_audience, b_audience):
        return False
    if a_audience in ("ALL", "STUDENTS") or b_audience in ("ALL", "STUDENTS"):
        return True
    return a_class == b_class


def find_conflict(title, event_date, start, end, venue, audience, class_id,
                  exclude_id=None, kind=None):
    same_day = ScheduleEvent.query.filter(
        ScheduleEvent.event_date == event_date,
        ScheduleEvent.is_active.is_(True),
    ).all()
    title_key = title.strip().lower()
    venue_key = (venue or "").strip().lower()
    for ev in same_day:
        if exclude_id is not None and ev.id == exclude_id:
            continue
        ev_venue = (ev.venue or "").strip().lower()
        same_scope = ev.audience == audience and ev.class_group_id == class_id
        same_title = ev.title.strip().lower() == title_key
        same_slot = ev.start_time == start or (venue_key and ev_venue == venue_key)
        if same_scope and same_title and same_slot:
            return f"'{ev.title}' is already scheduled on this date."
        if (
            kind == "EXAM" and ev.kind == "EXAM" and start and ev.start_time
            and shares_students(ev.audience, ev.class_group_id, audience, class_id)
            and times_overlap(start, end, ev.start_time, ev.end_time)
        ):
            return f"Students already have the exam '{ev.title}' at that time."
        if venue_key and ev_venue == venue_key and times_overlap(
            start, end, ev.start_time, ev.end_time
        ):
            return f"Venue '{ev.venue}' is already booked at that time by '{ev.title}'."
    return None


def parse_time(raw):
    if not raw:
        return None
    return datetime.strptime(raw, "%H:%M").time()


@schedule_bp.route("/")
@roles_required(*ALL_ROLES)
def index():
    view = request.args.get("view", "upcoming")
    if view not in VIEWS or (view == "archived" and current_user.role not in STAFF_ROLES):
        view = "upcoming"
    events = schedule_service.visible_events(current_user, view).limit(200).all()
    return render_template(
        "schedule/index.html",
        events=events,
        view=view,
        can_post=current_user.role in STAFF_ROLES,
        is_staff=current_user.role in STAFF_ROLES,
    )


@schedule_bp.route("/new", methods=["GET", "POST"])
@roles_required(*STAFF_ROLES)
def new():
    is_hod = current_user.role == "HOD"
    classes = announcement_service.postable_classes(current_user)
    audiences = ("ALL", "STUDENTS", "STAFF", "CLASS") if is_hod else ("CLASS",)
    kinds = KINDS if is_hod else ("EXAM", "EVENT")
    form = {
        "title": "", "kind": kinds[0], "event_date": "", "start_time": "",
        "end_time": "", "venue": "", "description": "",
        "audience": audiences[0], "class_group_id": "",
    }

    if request.method == "POST":
        for key in form:
            form[key] = request.form.get(key, "").strip()

        errors = []
        if not form["title"] or len(form["title"]) > 120:
            errors.append("Title is required (maximum 120 characters).")
        if form["kind"] not in kinds:
            errors.append("Choose a valid type.")
        if form["audience"] not in audiences:
            errors.append("You cannot post to that audience.")
        if len(form["venue"]) > 80:
            errors.append("Venue is too long (maximum 80 characters).")
        if len(form["description"]) > 1000:
            errors.append("Description is too long (maximum 1000 characters).")

        event_date = None
        try:
            event_date = date.fromisoformat(form["event_date"])
        except ValueError:
            errors.append("Enter a valid date.")

        start = end = None
        try:
            start = parse_time(form["start_time"])
            end = parse_time(form["end_time"])
        except ValueError:
            errors.append("Enter valid times.")
        if start and end and end <= start:
            errors.append("End time must be after the start time.")

        class_id = None
        if form["audience"] == "CLASS":
            valid = {c.id for c in classes}
            try:
                class_id = int(form["class_group_id"])
            except ValueError:
                class_id = None
            if class_id not in valid:
                errors.append("Choose one of your classes.")

        if not errors:
            conflict = find_conflict(
                form["title"], event_date, start, end, form["venue"],
                form["audience"], class_id, kind=form["kind"],
            )
            if conflict:
                errors.append(conflict)

        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            db.session.add(
                ScheduleEvent(
                    title=form["title"],
                    kind=form["kind"],
                    description=form["description"] or None,
                    event_date=event_date,
                    start_time=start,
                    end_time=end,
                    venue=form["venue"] or None,
                    audience=form["audience"],
                    class_group_id=class_id,
                    created_by=current_user.id,
                )
            )
            db.session.commit()
            flash("Added to the schedule.", "success")
            return redirect(url_for("schedule.index"))

    return render_template(
        "schedule/new.html", classes=classes, audiences=audiences, kinds=kinds, form=form
    )


@schedule_bp.route("/<int:event_id>/archive", methods=["POST"])
@roles_required(*STAFF_ROLES)
def archive(event_id):
    event = db.session.get(ScheduleEvent, event_id)
    if event is None or not (current_user.role == "HOD" or event.created_by == current_user.id):
        abort(404)
    event.is_active = False   # archived, never deleted
    db.session.commit()
    flash("Event archived.", "success")
    return redirect(url_for("schedule.index"))


def read_event_form(kinds, audiences, classes):
    keys = ("title", "kind", "event_date", "start_time", "end_time",
            "venue", "description", "audience", "class_group_id")
    form = {key: request.form.get(key, "").strip() for key in keys}
    errors = []
    if not form["title"] or len(form["title"]) > 120:
        errors.append("Title is required (maximum 120 characters).")
    if form["kind"] not in kinds:
        errors.append("Choose a valid type.")
    if form["audience"] not in audiences:
        errors.append("You cannot post to that audience.")
    if len(form["venue"]) > 80:
        errors.append("Venue is too long (maximum 80 characters).")
    if len(form["description"]) > 1000:
        errors.append("Description is too long (maximum 1000 characters).")

    event_date = None
    try:
        event_date = date.fromisoformat(form["event_date"])
    except ValueError:
        errors.append("Enter a valid date.")

    start = end = None
    try:
        start = parse_time(form["start_time"])
        end = parse_time(form["end_time"])
    except ValueError:
        errors.append("Enter valid times.")
    if start and end and end <= start:
        errors.append("End time must be after the start time.")

    class_id = None
    if form["audience"] == "CLASS":
        valid = {c.id for c in classes}
        try:
            class_id = int(form["class_group_id"])
        except ValueError:
            class_id = None
        if class_id not in valid:
            errors.append("Choose one of your classes.")
    return form, errors, event_date, start, end, class_id


@schedule_bp.route("/<int:event_id>/edit", methods=["GET", "POST"])
@roles_required(*STAFF_ROLES)
def edit(event_id):
    event = db.session.get(ScheduleEvent, event_id)
    is_hod = current_user.role == "HOD"
    if event is None or not event.is_active or not (is_hod or event.created_by == current_user.id):
        abort(404)

    classes = announcement_service.postable_classes(current_user)
    audiences = ("ALL", "STUDENTS", "STAFF", "CLASS") if is_hod else ("CLASS",)
    kinds = KINDS if is_hod else ("EXAM", "EVENT")

    form = {
        "title": event.title,
        "kind": event.kind,
        "event_date": event.event_date.isoformat(),
        "start_time": event.start_time.strftime("%H:%M") if event.start_time else "",
        "end_time": event.end_time.strftime("%H:%M") if event.end_time else "",
        "venue": event.venue or "",
        "description": event.description or "",
        "audience": event.audience,
        "class_group_id": str(event.class_group_id) if event.class_group_id else "",
    }

    if request.method == "POST":
        form, errors, event_date, start, end, class_id = read_event_form(kinds, audiences, classes)
        if not errors:
            conflict = find_conflict(
                form["title"], event_date, start, end, form["venue"],
                form["audience"], class_id, exclude_id=event.id, kind=form["kind"],
            )
            if conflict:
                errors.append(conflict)
        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            event.title = form["title"]
            event.kind = form["kind"]
            event.description = form["description"] or None
            event.event_date = event_date
            event.start_time = start
            event.end_time = end
            event.venue = form["venue"] or None
            event.audience = form["audience"]
            event.class_group_id = class_id
            db.session.commit()
            flash("Schedule item updated.", "success")
            return redirect(url_for("schedule.index"))

    return render_template(
        "schedule/edit.html",
        event=event, form=form, classes=classes, audiences=audiences, kinds=kinds,
    )
