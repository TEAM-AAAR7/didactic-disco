from app.models import Student
from app.models.user import User
from app.services import attendance_service, calculations, risk_service


def _students(class_group_id):
    return (
        Student.query.join(User, Student.user_id == User.id)
        .filter(Student.class_group_id == class_group_id, User.status == "ACTIVE")
        .order_by(Student.register_no)
        .all()
    )


def attendance_report(class_group_id):
    data = attendance_service.class_attendance(class_group_id)
    headers = ["Register no", "Name", "Classes attended", "Total classes", "Percentage", "Status"]
    labels = {"OK": "On track", "WARN": "At risk", "LOW": "Low", "NONE": "No data"}
    rows = []
    for s in _students(class_group_id):
        r = data.get(s.id)
        if r:
            rows.append([s.register_no, s.user.name, r["attended"], r["total"],
                         r["pct"], labels[r["status"]]])
        else:
            rows.append([s.register_no, s.user.name, 0, 0, "", "No data"])
    return headers, rows


def results_report(class_group_id):
    headers = ["Register no", "Name", "CGPA", "Credits counted", "Arrears"]
    rows = []
    for s in _students(class_group_id):
        res = calculations.student_results(s)
        cgpa = "" if res["cgpa"] is None else f"{res['cgpa']:.2f}"
        rows.append([s.register_no, s.user.name, cgpa, res["total_credits"], res["arrears"]])
    return headers, rows


def risk_report(class_group_id):
    headers = ["Register no", "Name", "Attendance %", "Marks average %", "Risk", "Reason"]
    rows = []
    for r in risk_service.class_risk(class_group_id):
        rows.append([
            r["student"].register_no,
            r["student"].user.name,
            "" if r["attendance_pct"] is None else r["attendance_pct"],
            "" if r["marks_avg"] is None else r["marks_avg"],
            {"HIGH": "High", "MEDIUM": "Medium", "OK": "On track"}[r["level"]],
            ", ".join(r["reasons"]),
        ])
    return headers, rows


REPORTS = {
    "attendance": ("Attendance summary", attendance_report),
    "results": ("Results (GPA / CGPA)", results_report),
    "risk": ("At-risk students", risk_report),
}


def safe_cell(value):
    """Stop spreadsheet formula injection when a CSV is opened in Excel."""
    text = "" if value is None else str(value)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text