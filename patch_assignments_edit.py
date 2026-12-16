from pathlib import Path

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

# 1. append edit route
routes = Path("app/blueprints/assignments/routes.py")
text = routes.read_text(encoding="utf-8")
if "def edit(assignment_id)" in text:
    raise SystemExit("edit route already present")
route_code = '''

@assignments_bp.route("/<int:assignment_id>/edit", methods=["GET", "POST"])
@roles_required(*STAFF_ROLES)
def edit(assignment_id):
    item = db.session.get(StudentAssignment, assignment_id)
    if item is None or not staff_can_access(item):
        abort(404)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        instructions = request.form.get("instructions", "").strip()
        due_raw = request.form.get("due_date", "").strip()
        marks_raw = request.form.get("max_marks", "").strip()
        due_date = None
        max_marks = None
        error = None

        if not 3 <= len(title) <= 120:
            error = "Assignment title must be 3-120 characters."
        elif not 5 <= len(instructions) <= 10000:
            error = "Instructions must be 5-10,000 characters."
        elif due_raw:
            try:
                due_date = date.fromisoformat(due_raw)
            except ValueError:
                error = "Enter a valid due date."
        if error is None and marks_raw:
            try:
                max_marks = int(marks_raw)
                if not 1 <= max_marks <= 10000:
                    raise ValueError
            except ValueError:
                error = "Maximum marks must be a whole number between 1 and 10,000."

        if error:
            flash(error, "danger")
        else:
            item.title = title
            item.instructions = instructions
            item.due_date = due_date
            item.max_marks = max_marks
            db.session.commit()
            flash("Assignment updated.", "success")
            return redirect(url_for("assignments.detail", assignment_id=item.id))

    return render_template("assignments/edit.html", assignment=item)
'''
routes.write_text(text.rstrip() + "\n" + route_code, encoding="utf-8")
print("ok", routes)

# 2. Edit button in staff list row
patch("app/templates/assignments/staff_list.html", [
    ('''<td class="text-end"><a class="btn btn-sm btn-outline-primary" href="{{ url_for('assignments.detail', assignment_id=item.id) }}">View</a></td>''',
     '''<td class="text-end text-nowrap"><a class="btn btn-sm btn-outline-primary" href="{{ url_for('assignments.detail', assignment_id=item.id) }}">View</a> <a class="btn btn-sm btn-outline-dark" href="{{ url_for('assignments.edit', assignment_id=item.id) }}">Edit</a></td>'''),
])

# 3. Edit button on staff detail page header
patch("app/templates/assignments/staff_detail.html", [
    ('''<a class="text-decoration-none" href="{{ url_for('assignments.index') }}">← Back to student assignments</a>''',
     '''<div class="d-flex justify-content-between align-items-center gap-2"><a class="text-decoration-none" href="{{ url_for('assignments.index') }}">← Back to student assignments</a><a class="btn btn-sm btn-outline-dark" href="{{ url_for('assignments.edit', assignment_id=assignment.id) }}">Edit assignment</a></div>'''),
])