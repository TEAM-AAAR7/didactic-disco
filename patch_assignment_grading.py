from pathlib import Path

def patch(path, replacements, append=None):
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    for old, new in replacements:
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"ANCHOR x{count} in {path}: {old[:70]!r}")
        text = text.replace(old, new)
    if append:
        if append.strip() in text:
            raise SystemExit(f"APPEND already present in {path}")
        text = text.rstrip() + "\n\n" + append.strip() + "\n"
    p.write_text(text, encoding="utf-8")
    print("ok", path)

patch("app/models/student_assignment.py", [
    (
'''    submitted_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    assignment = db.relationship("StudentAssignment", back_populates="submissions")
    student = db.relationship("Student")''',
'''    submitted_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    marks_awarded = db.Column(db.Integer, nullable=True)
    feedback = db.Column(db.Text, nullable=True)
    graded_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    graded_at = db.Column(db.DateTime(timezone=True), nullable=True)

    assignment = db.relationship("StudentAssignment", back_populates="submissions")
    student = db.relationship("Student")
    grader = db.relationship("User", foreign_keys=[graded_by])'''
    ),
])

patch("app/blueprints/assignments/routes.py", [], append='''
@assignments_bp.route("/submissions/<int:submission_id>/grade", methods=["POST"])
@roles_required(*STAFF_ROLES)
def grade_submission(submission_id):
    submission = db.session.get(AssignmentSubmission, submission_id)
    if submission is None or not staff_can_access(submission.assignment):
        abort(404)

    assignment = submission.assignment
    marks_raw = request.form.get("marks_awarded", "").strip()
    feedback = request.form.get("feedback", "").strip()
    error = None
    marks = None

    if not marks_raw:
        error = "Enter marks."
    else:
        try:
            marks = int(marks_raw)
        except ValueError:
            error = "Marks must be a whole number."
        else:
            if marks < 0:
                error = "Marks cannot be negative."
            elif assignment.max_marks is not None and marks > assignment.max_marks:
                error = f"Marks cannot exceed {assignment.max_marks}."
            elif marks > 10000:
                error = "Marks are too large."

    if error is None and len(feedback) > 5000:
        error = "Feedback must be 5,000 characters or fewer."

    if error:
        flash(error, "danger")
    else:
        submission.marks_awarded = marks
        submission.feedback = feedback or None
        submission.graded_by = current_user.id
        submission.graded_at = datetime.now(timezone.utc)
        db.session.commit()
        flash("Grade saved.", "success")

    return redirect(url_for("assignments.detail", assignment_id=assignment.id))
''')