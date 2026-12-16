from pathlib import Path

def patch(path, replacements):
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    for old, new in replacements:
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"ANCHOR x{count} in {path}: {old[:60]!r}")
        text = text.replace(old, new)
    p.write_text(text, encoding="utf-8")
    print("ok", path)

patch("app/blueprints/assignments/routes.py", [
    ('STAFF_ROLES = ("HOD", "LECTURER")',
     'STAFF_ROLES = ("HOD", "LECTURER", "CLASS_TEACHER")'),
    ('    if current_user.role == "LECTURER":\n        query = query.filter_by(lecturer_id=current_user.id)',
     '    if current_user.role in ("LECTURER", "CLASS_TEACHER"):\n        query = query.filter_by(lecturer_id=current_user.id)'),
    ('    return current_user.role == "LECTURER" and link.lecturer_id == current_user.id',
     '    return current_user.role in ("LECTURER", "CLASS_TEACHER") and link.lecturer_id == current_user.id'),
    ('    if current_user.role == "LECTURER":\n        query = query.join(TeachingAssignment).filter(',
     '    if current_user.role in ("LECTURER", "CLASS_TEACHER"):\n        query = query.join(TeachingAssignment).filter('),
])