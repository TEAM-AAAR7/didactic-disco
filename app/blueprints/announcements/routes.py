from datetime import timedelta, timezone

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from app.models import Announcement, AnnouncementRead, PersonalAnnouncementArchive
from app.services import announcement_service
from app.services.authorization import roles_required

announcements_bp = Blueprint("announcements", __name__, url_prefix="/announcements")

ALL_ROLES = ("HOD", "CLASS_TEACHER", "LECTURER", "STUDENT")
STAFF_ROLES = ("HOD", "CLASS_TEACHER", "LECTURER")
IST = timezone(timedelta(hours=5, minutes=30))


@announcements_bp.app_context_processor
def helpers():
    def unread_announcements():
        if not current_user.is_authenticated:
            return 0
        return announcement_service.unread_count(current_user)

    return {"unread_announcements": unread_announcements}


@announcements_bp.route("/")
@roles_required(*ALL_ROLES)
def index():
    items = announcement_service.visible_announcements(current_user).limit(100).all()
    fresh = announcement_service.unread_ids(current_user)
    announcement_service.mark_read(current_user, fresh)
    return render_template(
        "announcements/index.html",
        items=items,
        fresh=fresh,
        can_post=current_user.role in STAFF_ROLES,
        archived_view=False,
    )


@announcements_bp.route("/archived")
@roles_required(*ALL_ROLES)
def archived():
    items = announcement_service.visible_announcements(current_user, archived=True).limit(100).all()
    return render_template(
        "announcements/index.html",
        items=items,
        fresh=set(),
        can_post=False,
        archived_view=True,
    )


@announcements_bp.route("/<int:announcement_id>/hide-for-me", methods=["POST"])
@roles_required(*ALL_ROLES)
def hide_for_me(announcement_id):
    item = db.session.get(Announcement, announcement_id)
    if item is None or item not in announcement_service.visible_announcements(current_user).all():
        abort(404)
    existing = PersonalAnnouncementArchive.query.filter_by(
        announcement_id=item.id, user_id=current_user.id
    ).first()
    if existing is None:
        db.session.add(PersonalAnnouncementArchive(
            announcement_id=item.id, user_id=current_user.id
        ))
        db.session.commit()
    flash("Announcement hidden from your feed.", "success")
    return redirect(url_for("announcements.index"))


@announcements_bp.route("/<int:announcement_id>/restore-for-me", methods=["POST"])
@roles_required(*ALL_ROLES)
def restore_for_me(announcement_id):
    item = db.session.get(Announcement, announcement_id)
    if item is None:
        abort(404)
    archived = PersonalAnnouncementArchive.query.filter_by(
        announcement_id=item.id, user_id=current_user.id
    ).first()
    if archived is not None:
        db.session.delete(archived)
        db.session.commit()
    flash("Announcement restored to your feed.", "success")
    return redirect(url_for("announcements.archived"))


@announcements_bp.route("/new", methods=["GET", "POST"])
@roles_required(*STAFF_ROLES)
def new():
    classes = announcement_service.postable_classes(current_user)
    allowed = ("ALL", "STUDENTS", "STAFF", "CLASS") if current_user.role == "HOD" else ("CLASS",)
    form = {"title": "", "body": "", "audience": allowed[0], "class_group_id": ""}

    if request.method == "POST":
        form["title"] = request.form.get("title", "").strip()
        form["body"] = request.form.get("body", "").strip()
        form["audience"] = request.form.get("audience", "")
        form["class_group_id"] = request.form.get("class_group_id", "")

        errors = []
        if not form["title"] or len(form["title"]) > 120:
            errors.append("Title is required (maximum 120 characters).")
        if not form["body"] or len(form["body"]) > 2000:
            errors.append("Message is required (maximum 2000 characters).")
        if form["audience"] not in allowed:
            errors.append("You cannot post to that audience.")

        class_id = None
        if form["audience"] == "CLASS":
            valid = {c.id for c in classes}
            try:
                class_id = int(form["class_group_id"])
            except ValueError:
                class_id = None
            if class_id not in valid:
                errors.append("Choose one of your classes.")

        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            db.session.add(
                Announcement(
                    title=form["title"],
                    body=form["body"],
                    audience=form["audience"],
                    class_group_id=class_id,
                    created_by=current_user.id,
                )
            )
            db.session.commit()
            flash("Announcement posted.", "success")
            return redirect(url_for("announcements.index"))

    return render_template(
        "announcements/new.html", classes=classes, allowed=allowed, form=form
    )


@announcements_bp.route("/<int:announcement_id>/viewers")
@roles_required(*STAFF_ROLES)
def viewers(announcement_id):
    item = db.session.get(Announcement, announcement_id)
    if item is None or not (current_user.role == "HOD" or item.created_by == current_user.id):
        abort(404)

    reads = {
        r.user_id: r
        for r in AnnouncementRead.query.filter_by(announcement_id=item.id).all()
    }
    rows = []
    for person in announcement_service.audience_users(item):
        read = reads.get(person.id)
        seen_at = None
        if read is not None:
            if read.read_at is None:
                seen_at = "Earlier"
            else:
                stamp = read.read_at
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=timezone.utc)
                seen_at = stamp.astimezone(IST).strftime("%d %b %Y, %I:%M %p")
        rows.append({"person": person, "seen": read is not None, "seen_at": seen_at})

    rows.sort(key=lambda r: (r["seen"], r["person"].name))
    return render_template(
        "announcements/viewers.html",
        item=item,
        rows=rows,
        seen_count=sum(1 for r in rows if r["seen"]),
    )


@announcements_bp.route("/<int:announcement_id>/archive", methods=["POST"])
@roles_required(*STAFF_ROLES)
def archive(announcement_id):
    item = db.session.get(Announcement, announcement_id)
    if item is None or not (current_user.role == "HOD" or item.created_by == current_user.id):
        abort(404)
    item.is_active = False
    db.session.commit()
    flash("Announcement archived.", "success")
    return redirect(url_for("announcements.index"))


@announcements_bp.route("/<int:announcement_id>/edit", methods=["GET", "POST"])
@roles_required(*STAFF_ROLES)
def edit(announcement_id):
    item = db.session.get(Announcement, announcement_id)
    if item is None or not (current_user.role == "HOD" or item.created_by == current_user.id):
        abort(404)

    classes = announcement_service.postable_classes(current_user)
    if item.class_group is not None and all(c.id != item.class_group_id for c in classes):
        classes = [item.class_group] + classes

    allowed = ("ALL", "STUDENTS", "STAFF", "CLASS") if current_user.role == "HOD" else ("CLASS",)
    form = {
        "title": item.title,
        "body": item.body,
        "audience": item.audience,
        "class_group_id": str(item.class_group_id) if item.class_group_id else "",
    }

    if request.method == "POST":
        form["title"] = request.form.get("title", "").strip()
        form["body"] = request.form.get("body", "").strip()
        form["audience"] = request.form.get("audience", "")
        form["class_group_id"] = request.form.get("class_group_id", "")

        errors = []
        if not form["title"] or len(form["title"]) > 120:
            errors.append("Title is required (maximum 120 characters).")
        if not form["body"] or len(form["body"]) > 2000:
            errors.append("Message is required (maximum 2000 characters).")
        if form["audience"] not in allowed:
            errors.append("You cannot post to that audience.")

        class_id = None
        if form["audience"] == "CLASS":
            valid = {c.id for c in classes}
            try:
                class_id = int(form["class_group_id"])
            except ValueError:
                class_id = None
            if class_id not in valid:
                errors.append("Choose one of your classes.")

        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            item.title = form["title"]
            item.body = form["body"]
            item.audience = form["audience"]
            item.class_group_id = class_id
            db.session.commit()
            flash("Announcement updated.", "success")
            return redirect(url_for("announcements.index"))

    return render_template(
        "announcements/edit.html",
        item=item,
        classes=classes,
        allowed=allowed,
        form=form,
    )
