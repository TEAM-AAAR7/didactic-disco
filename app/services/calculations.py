from app.extensions import db
from app.models import Assessment, Mark, Subject, TeachingAssignment

# (minimum percentage, grade, grade points). Edit here to match the college scale.
GRADE_SCALE = [
    (90, "O", 10),
    (80, "A+", 9),
    (70, "A", 8),
    (60, "B+", 7),
    (50, "B", 6),
    (40, "C", 5),
    (0, "U", 0),
]
PASS_POINTS = 5  # grade C or above is a pass


def grade_for(pct):
    for minimum, grade, points in GRADE_SCALE:
        if pct >= minimum:
            return grade, points
    return "U", 0


def _weighted(rows):
    credits = sum(r["credits"] for r in rows)
    if not credits:
        return None
    return round(sum(r["points"] * r["credits"] for r in rows) / credits, 2)


def student_results(student):
    data = (
        db.session.query(Subject, Assessment, Mark)
        .select_from(Mark)
        .join(Assessment, Mark.assessment_id == Assessment.id)
        .join(TeachingAssignment, Assessment.assignment_id == TeachingAssignment.id)
        .join(Subject, TeachingAssignment.subject_id == Subject.id)
        .filter(Mark.student_id == student.id, Assessment.is_active.is_(True))
        .all()
    )

    per_subject = {}
    for subject, assessment, mark in data:
        pct = 0.0 if mark.is_absent else (mark.marks_obtained or 0) * 100 / assessment.max_marks
        entry = per_subject.setdefault(subject.id, {"subject": subject, "pcts": []})
        entry["pcts"].append(pct)

    by_semester = {}
    all_rows = []
    for entry in per_subject.values():
        subject = entry["subject"]
        pct = round(sum(entry["pcts"]) / len(entry["pcts"]), 1)
        grade, points = grade_for(pct)
        row = {
            "code": subject.code,
            "name": subject.name,
            "credits": subject.credits,
            "pct": pct,
            "grade": grade,
            "points": points,
            "passed": points >= PASS_POINTS,
        }
        by_semester.setdefault(subject.semester, []).append(row)
        all_rows.append(row)

    semesters = []
    for sem in sorted(by_semester):
        rows = sorted(by_semester[sem], key=lambda r: r["code"])
        semesters.append(
            {
                "semester": sem,
                "subjects": rows,
                "gpa": _weighted(rows),
                "credits": sum(r["credits"] for r in rows),
                "arrears": sum(1 for r in rows if not r["passed"]),
            }
        )

    return {
        "semesters": semesters,
        "cgpa": _weighted(all_rows),
        "total_credits": sum(r["credits"] for r in all_rows),
        "arrears": sum(1 for r in all_rows if not r["passed"]),
    }