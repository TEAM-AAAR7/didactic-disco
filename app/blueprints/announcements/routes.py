from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from app.models import Announcement, AnnouncementRead
from app.services import announcement_service
from app.services.authorization import roles_required

announcements_bp = Blueprint("announcements", __name__, url_prefix="/announcements")

ALL_ROLES = ("HOD", "CLASS_TEACHER", "LECTURER", "STUDENT")
STAFF_ROLES = ("HOD", "CLASS_TEACHER", "LECTURER")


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
    for item in items:
        if item.id in fresh:
            db.session.add(AnnouncementRead(announcement_id=item.id, user_id=current_user.id))
    db.session.commit()
    return render_template(
        "announcements/index.html",
        items=items,
        fresh=fresh,
        can_post=current_user.role in STAFF_ROLES,
    )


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