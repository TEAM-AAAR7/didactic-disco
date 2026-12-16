from pathlib import Path

EDIT_HTML = '''{% extends "base.html" %}
{% block title %}Edit Announcement | ARETE Stay.Ahead{% endblock %}
{% block content %}
<h1 class="h3 mb-3">Edit announcement</h1>

<form method="post" style="max-width: 560px;">
  <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">

  <div class="mb-3">
    <label class="form-label">Send to</label>
    <select class="form-select" name="audience" id="audience">
      {% for a in allowed %}
        <option value="{{ a }}" {{ "selected" if a == form.audience }}>
          {{ {'ALL': 'Everyone', 'STUDENTS': 'All students', 'STAFF': 'All staff', 'CLASS': 'One class'}[a] }}
        </option>
      {% endfor %}
    </select>
  </div>

  <div class="mb-3">
    <label class="form-label">Class (only when sending to one class)</label>
    <select class="form-select" name="class_group_id">
      <option value="">Choose a class</option>
      {% for c in classes %}
        <option value="{{ c.id }}" {{ "selected" if form.class_group_id == c.id|string }}>{{ c.label }}</option>
      {% endfor %}
    </select>
  </div>

  <div class="mb-3">
    <label class="form-label">Title</label>
    <input class="form-control" name="title" maxlength="120" value="{{ form.title }}" required>
  </div>

  <div class="mb-3">
    <label class="form-label">Message</label>
    <textarea class="form-control" name="body" rows="6" maxlength="2000" required>{{ form.body }}</textarea>
  </div>

  <button class="btn btn-dark">Save changes</button>
  <a class="btn btn-outline-dark" href="{{ url_for('announcements.index') }}">Cancel</a>
</form>
{% endblock %}
'''

ROUTE_CODE = '''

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
'''


def patch(path, replacements):
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    for old, new in replacements:
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"ANCHOR x{count} in {path}: {old[:70]!r}")
        text = text.replace(old, new)
    p.write_text(text, encoding="utf-8")
    print("ok", path)


# 1. route
routes = Path("app/blueprints/announcements/routes.py")
text = routes.read_text(encoding="utf-8")
if "def edit(announcement_id)" in text:
    raise SystemExit("edit route already present in announcements/routes.py")
routes.write_text(text.rstrip() + "\n" + ROUTE_CODE, encoding="utf-8")
print("ok", routes)

# 2. edit template
Path("app/templates/announcements/edit.html").write_text(EDIT_HTML, encoding="utf-8")
print("ok app/templates/announcements/edit.html")

# 3. Edit button in feed
patch("app/templates/announcements/index.html", [
    ('''{% if current_user.role == 'HOD' or a.created_by == current_user.id %}<a class="btn btn-outline-dark btn-sm" href="{{ url_for('announcements.viewers', announcement_id=a.id) }}">Who viewed</a>{% endif %}''',
     '''{% if current_user.role == 'HOD' or a.created_by == current_user.id %}<a class="btn btn-outline-dark btn-sm" href="{{ url_for('announcements.viewers', announcement_id=a.id) }}">Who viewed</a> <a class="btn btn-outline-primary btn-sm" href="{{ url_for('announcements.edit', announcement_id=a.id) }}">Edit</a>{% endif %}'''),
])

# 4. security_audit.py expectations
patch("security_audit.py", [
    ('    "students": {"HOD"},\n', '    "students": {"HOD", "CLASS_TEACHER"},\n'),
    ('    "messages": ALL,\n}\n', '    "messages": ALL,\n    "assignments": STAFF,\n}\n'),
    ('''OVERRIDES = {
    "/announcements/new": STAFF,
    "/schedule/new": STAFF,
    "/messages/groups/new": STAFF,
}
''',
     '''OVERRIDES = {
    "/announcements/new": STAFF,
    "/schedule/new": STAFF,
    "/messages/groups/new": STAFF,
    "/students/import": {"HOD"},
    "/assignments/mine": {"STUDENT"},
}
'''),
])