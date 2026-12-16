from datetime import datetime, timezone

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from app.models.messaging import MessageGroup
from app.models.user import User
from app.services import messaging_service as svc
from app.services.authorization import roles_required

messages_bp = Blueprint("messages", __name__, url_prefix="/messages")

ALL_ROLES = ("HOD", "CLASS_TEACHER", "LECTURER", "STUDENT")
STAFF_ROLES = ("HOD", "CLASS_TEACHER", "LECTURER")


@messages_bp.app_context_processor
def helpers():
    def unread_messages():
        if not current_user.is_authenticated:
            return 0
        return svc.unread_count(current_user)

    return {"unread_messages": unread_messages}


@messages_bp.route("/")
@roles_required(*ALL_ROLES)
def index():
    return render_template(
        "messages/index.html",
        convos=svc.conversations(current_user),
        groups=svc.my_groups(current_user),
        is_staff=current_user.role in STAFF_ROLES,
        archived_view=False,
    )


@messages_bp.route("/archived")
@roles_required(*ALL_ROLES)
def archived():
    return render_template(
        "messages/index.html",
        convos=svc.conversations(current_user, archived=True),
        groups=[],
        is_staff=current_user.role in STAFF_ROLES,
        archived_view=True,
    )


@messages_bp.route("/with/<int:user_id>/archive", methods=["POST"])
@roles_required(*ALL_ROLES)
def archive_conversation(user_id):
    other = db.session.get(User, user_id)
    if other is None or other.id == current_user.id or not svc.has_history(current_user, other):
        abort(404)
    svc.set_conversation_archived(current_user, other, True)
    flash("Conversation archived for you.", "success")
    return redirect(url_for("messages.index"))


@messages_bp.route("/with/<int:user_id>/restore", methods=["POST"])
@roles_required(*ALL_ROLES)
def restore_conversation(user_id):
    other = db.session.get(User, user_id)
    if other is None or other.id == current_user.id or not svc.has_history(current_user, other):
        abort(404)
    svc.set_conversation_archived(current_user, other, False)
    flash("Conversation restored to your inbox.", "success")
    return redirect(url_for("messages.archived"))


@messages_bp.route("/with/<int:user_id>/clear", methods=["POST"])
@roles_required(*ALL_ROLES)
def clear_conversation(user_id):
    other = db.session.get(User, user_id)
    if other is None or other.id == current_user.id or not svc.has_history(current_user, other):
        abort(404)
    svc.clear_conversation_for_user(current_user, other)
    flash("Previous messages cleared from your view only.", "success")
    return redirect(url_for("messages.thread", user_id=other.id))


@messages_bp.route("/new", methods=["GET", "POST"])
@roles_required(*ALL_ROLES)
def new():
    people = svc.allowed_recipients(current_user)
    selected = request.args.get("to", type=int)
    body = ""

    if request.method == "POST":
        selected = request.form.get("to", type=int)
        body = request.form.get("body", "")
        recipient = db.session.get(User, selected) if selected else None
        if recipient is None:
            flash("Choose who to message.", "danger")
        else:
            try:
                svc.send_direct(current_user, recipient, body)
                return redirect(url_for("messages.thread", user_id=recipient.id))
            except ValueError as e:
                flash(str(e), "danger")
            except PermissionError as e:
                flash(str(e), "danger")

    return render_template("messages/new.html", people=people, selected=selected, body=body)


@messages_bp.route("/with/<int:user_id>", methods=["GET", "POST"])
@roles_required(*ALL_ROLES)
def thread(user_id):
    other = db.session.get(User, user_id)
    if other is None or other.id == current_user.id:
        abort(404)
    allowed = svc.can_message(current_user, other)
    if not allowed and not svc.has_history(current_user, other):
        abort(404)

    if request.method == "POST":
        if not allowed:
            abort(403)
        try:
            svc.send_direct(current_user, other, request.form.get("body", ""))
        except ValueError as e:
            flash(str(e), "danger")
        return redirect(url_for("messages.thread", user_id=other.id))

    items = svc.view_rows(svc.thread(current_user, other), current_user)
    return render_template("messages/thread.html", other=other, items=items, can_send=allowed)


@messages_bp.route("/group/<int:group_id>", methods=["GET", "POST"])
@roles_required(*ALL_ROLES)
def group_chat(group_id):
    group = db.session.get(MessageGroup, group_id)
    if group is None or not svc.is_member(current_user, group):
        abort(404)
    can_post = svc.can_post(current_user, group)

    if request.method == "POST":
        if not can_post:
            abort(403)
        try:
            svc.send_group(current_user, group, request.form.get("body", ""))
        except ValueError as e:
            flash(str(e), "danger")
        return redirect(url_for("messages.group_chat", group_id=group.id))

    items = svc.view_rows(svc.group_messages(group), current_user)
    return render_template(
        "messages/group.html",
        group=group,
        items=items,
        members=svc.group_members(group),
        can_post=can_post,
        can_archive=(
            group.group_type == "CUSTOM"
            and (current_user.role == "HOD" or group.created_by == current_user.id)
        ),
    )


@messages_bp.route("/groups/new", methods=["GET", "POST"])
@roles_required(*STAFF_ROLES)
def new_group():
    people = svc.allowed_recipients(current_user)
    name = ""

    if request.method == "POST":
        name = request.form.get("name", "")
        ids = []
        for raw in request.form.getlist("members"):
            if raw.isdigit():
                ids.append(int(raw))
        try:
            group = svc.create_custom_group(current_user, name, ids)
            return redirect(url_for("messages.group_chat", group_id=group.id))
        except ValueError as e:
            flash(str(e), "danger")

    return render_template("messages/new_group.html", people=people, name=name)


@messages_bp.route("/group/<int:group_id>/archive", methods=["POST"])
@roles_required(*STAFF_ROLES)
def archive_group(group_id):
    group = db.session.get(MessageGroup, group_id)
    if (
        group is None
        or group.group_type != "CUSTOM"
        or not (current_user.role == "HOD" or group.created_by == current_user.id)
    ):
        abort(404)
    group.is_active = False   # archived, never deleted
    db.session.commit()
    flash("Group archived.", "success")
    return redirect(url_for("messages.index"))