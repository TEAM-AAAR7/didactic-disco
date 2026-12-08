from app.extensions import db
from app.models import Assessment, Mark, Student, Subject, TeachingAssignment


def _pct(obtained, maximum):
    if obtained is None or not maximum:
        return None
    return round(obtained * 100 / maximum, 1)


def student_marks(student):
    """Marks grouped by subject for one student (active assessments only)."""
    rows = (
        db.session.query(Mark, Assessment, Subject)
        .join(Assessment, Mark.assessment_id == Assessment.id)
        .join(TeachingAssignment, Assessment.assignment_id == TeachingAssignment.id)
        .join(Subject, TeachingAssignment.subject_id == Subject.id)
        .filter(Mark.student_id == student.id, Assessment.is_active.is_(True))
        .order_by(Subject.code, Assessment.assessment_date, Assessment.id)
        .all()
    )
    grouped = {}
    for mark, assessment, subject in rows:
        group = grouped.setdefault(
            subject.code, {"code": subject.code, "name": subject.name, "items": []}
        )
        group["items"].append(
            {
                "name": assessment.name,
                "category": assessment.category,
                "date": assessment.assessment_date,
                "max": assessment.max_marks,
                "obtained": mark.marks_obtained,
                "absent": mark.is_absent,
                "pct": _pct(mark.marks_obtained, assessment.max_marks),
            }
        )
    return list(grouped.values())