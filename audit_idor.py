"""IDOR audit: other people's records must be denied (403/404).
Run: python audit_idor.py"""
import csv
import sys

from app import create_app
from security_audit import ROLE_LOGINS, build_clients, status


def pick(app):
    from app.models import ClassGroup, Student, TeachingAssignment, User
    d = {}
    with app.app_context():
        u = {r: User.query.filter_by(login_id=l).first() for r, l in ROLE_LOGINS.items()}
        d["ct_id"], d["lec_id"] = u["CLASS_TEACHER"].id, u["LECTURER"].id
        d["hod_id"], d["stu_user_id"] = u["HOD"].id, u["STUDENT"].id

        me = Student.query.filter_by(user_id=u["STUDENT"].id).first()
        d["my_class"] = me.class_group_id
        d["my_student"] = me.id

        own_cls = ClassGroup.query.filter_by(class_teacher_id=u["CLASS_TEACHER"].id).first()
        d["ct_class"] = own_cls.id if own_cls else None
        s_own = Student.query.filter_by(class_group_id=d["ct_class"]).first() if own_cls else None
        d["ct_student"] = s_own.id if s_own else None

        other = ClassGroup.query.filter(
            ClassGroup.class_teacher_id != u["CLASS_TEACHER"].id).first()
        d["ct_other_class"] = other.id if other else None
        s_oth = Student.query.filter_by(class_group_id=other.id).first() if other else None
        d["ct_other_student"] = s_oth.id if s_oth else None
        d["ct_other_student_user"] = s_oth.user_id if s_oth else None

        lec_ta = TeachingAssignment.query.filter_by(
            lecturer_id=u["LECTURER"].id, is_active=True).first()
        d["lec_ta"] = lec_ta.id if lec_ta else None
        oth_ta = TeachingAssignment.query.filter(
            TeachingAssignment.lecturer_id != u["LECTURER"].id,
            TeachingAssignment.lecturer_id != u["CLASS_TEACHER"].id).first()
        d["other_ta"] = oth_ta.id if oth_ta else None

        lec_classes = {t.class_group_id for t in TeachingAssignment.query.filter_by(
            lecturer_id=u["LECTURER"].id).all()}
        d["lec_unrelated_student_user"] = None
        for st in Student.query.all():
            if st.class_group_id not in lec_classes:
                d["lec_unrelated_student_user"] = st.user_id
                break

        mine = {t.lecturer_id for t in TeachingAssignment.query.filter_by(
            class_group_id=me.class_group_id).all()}
        mine.add(me.class_group and ClassGroup.query.get(me.class_group_id).class_teacher_id)
        stranger = User.query.filter(User.role.in_(["LECTURER", "CLASS_TEACHER"]),
                                     ~User.id.in_([m for m in mine if m])).first()
        d["stranger_staff"] = stranger.id if stranger else None
        cteach = ClassGroup.query.get(me.class_group_id).class_teacher_id
        d["my_class_teacher"] = cteach
        d["other_student_user"] = next(
            (s.user_id for s in Student.query.filter(Student.user_id != u["STUDENT"].id).all()), None)
    return d


def build_tests(d):
    t = []

    def add(role, path, expect, why):
        t.append((role, path, expect, why))

    if d["ct_student"]:
        add("CLASS_TEACHER", f"/risk/student/{d['ct_student']}", "ok", "own-class student")
    if d["ct_other_student"]:
        add("CLASS_TEACHER", f"/risk/student/{d['ct_other_student']}", "deny", "other-class student")
    add("HOD", f"/risk/student/{d['my_student']}", "ok", "HOD sees all")
    add("STUDENT", f"/risk/student/{d['my_student']}", "deny", "student role blocked")
    add("LECTURER", f"/risk/student/{d['my_student']}", "deny", "lecturer role blocked")

    if d["lec_ta"]:
        add("LECTURER", f"/attendance/mark/{d['lec_ta']}", "ok", "own assignment")
        add("LECTURER", f"/marks/assignment/{d['lec_ta']}/new", "ok", "own assignment")
    if d["other_ta"]:
        add("LECTURER", f"/attendance/mark/{d['other_ta']}", "deny", "other lecturer's assignment")
        add("LECTURER", f"/marks/assignment/{d['other_ta']}/new", "deny", "other lecturer's assignment")
        add("CLASS_TEACHER", f"/attendance/mark/{d['other_ta']}", "deny", "other lecturer's assignment")
        add("STUDENT", f"/attendance/mark/{d['other_ta']}", "deny", "student role blocked")
        add("HOD", f"/attendance/mark/{d['other_ta']}", "deny", "HOD does not mark")

    for kind in ("attendance", "results"):
        if d["ct_class"]:
            add("CLASS_TEACHER", f"/reports/{kind}/{d['ct_class']}", "ok", f"own class {kind}")
        if d["ct_other_class"]:
            add("CLASS_TEACHER", f"/reports/{kind}/{d['ct_other_class']}", "deny", f"other class {kind}")
        add("STUDENT", f"/reports/{kind}/{d['my_class']}", "deny", "student role blocked")
        add("LECTURER", f"/reports/{kind}/{d['my_class']}", "deny", "lecturer role blocked")

    if d["my_class_teacher"]:
        add("STUDENT", f"/messages/with/{d['my_class_teacher']}", "ok", "own class teacher")
    add("STUDENT", f"/messages/with/{d['hod_id']}", "ok", "HOD")
    if d["stranger_staff"]:
        add("STUDENT", f"/messages/with/{d['stranger_staff']}", "deny", "staff not of my class")
    if d["other_student_user"]:
        add("STUDENT", f"/messages/with/{d['other_student_user']}", "deny", "students cannot DM students")
    if d["lec_unrelated_student_user"]:
        add("LECTURER", f"/messages/with/{d['lec_unrelated_student_user']}", "deny", "student of a class I do not teach")
    return t


def main():
    app = create_app()
    app.config["PROPAGATE_EXCEPTIONS"] = False
    d = pick(app)
    missing = [k for k, v in d.items() if v is None]
    if missing:
        print("NOTE: no data for:", ", ".join(missing), "(related tests skipped)")
    clients = build_clients(app)
    rows, problems = [], []
    for role, path, expect, why in build_tests(d):
        st, _ = status(clients[role], path)
        if st.startswith("CRASH") or st == "500":
            res = "CRASH"
        elif expect == "ok":
            res = "PASS" if st == "200" else "DENIED"
        else:
            res = "PASS" if st in ("403", "404") else ("LEAK" if st == "200" else "ODD")
        rows.append([role, path, expect, st, res, why])
        if res != "PASS":
            problems.append(f"{res:7} {role:13} {path} got {st} (expected {expect}: {why})")

    with open("IDOR_MATRIX.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["role", "path", "expected", "status", "result", "reason"])
        w.writerows(rows)

    print(f"{'ROLE':14}{'RESULT':8}{'GOT':7}{'EXPECT':7} PATH  (reason)")
    for r in rows:
        print(f"{r[0]:14}{r[4]:8}{r[3]:7}{r[2]:7} {r[1]}  ({r[5]})")
    print(f"\n{len(rows)} tests")
    print("\nPROBLEMS" if problems else "\nNo problems found.")
    for p in problems:
        print("  ", p)
    print("\nIDOR_MATRIX.csv written")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()