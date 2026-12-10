import random
from datetime import date, time, timedelta

from app import create_app
from app.extensions import db
from app.models import (
    Announcement, Assessment, AttendanceRecord, AttendanceSession, ClassGroup,
    Mark, Message, ScheduleEvent, Student, StudyGoal, StudyTask, TeachingAssignment,
)
from app.models.user import User
from app.services import messaging_service

DEMO_PASSWORD = "Demo@12345"   # demo students log in with their register number
CLASS_ID = 1
rng = random.Random(2026)

NAMES = [
    "Arun Kumar", "Bharathi S", "Chitra Devi", "Dinesh Raj", "Elango M", "Fathima Begum",
    "Gokul Nath", "Harini P", "Imran Khan", "Janani R", "Karthik V", "Lakshmi Priya",
]
ATTENDANCE_RATES = [0.97, 0.93, 0.90, 0.86, 0.82, 0.78, 0.72, 0.60, 0.96, 0.88, 0.80, 0.55]
ABILITIES = [0.90, 0.80, 0.70, 0.65, 0.60, 0.55, 0.45, 0.35, 0.85, 0.75, 0.62, 0.40]

app = create_app()


def weekdays_back(count):
    days, d = [], date.today() - timedelta(days=1)
    while len(days) < count:
        if d.weekday() < 5:
            days.append(d)
        d -= timedelta(days=1)
    return sorted(days)


def ensure_user(login, name, role):
    user = User.query.filter_by(login_id=login).first()
    if user:
        return user
    user = User(
        login_id=login, name=name, email=f"{login}@demo.arete.local",
        role=role, status="ACTIVE", must_change_password=0,
    )
    user.set_password(DEMO_PASSWORD)
    db.session.add(user)
    db.session.flush()
    return user


def announce(title, body, audience, creator, class_id=None):
    if Announcement.query.filter_by(title=title).first():
        return
    db.session.add(Announcement(
        title=title, body=body, audience=audience,
        class_group_id=class_id, created_by=creator.id,
    ))


def add_event(title, kind, event_date, audience, creator, class_id=None,
              start=None, end=None, venue=None, description=None):
    if event_date < date.today() or ScheduleEvent.query.filter_by(title=title).first():
        return
    db.session.add(ScheduleEvent(
        title=title, kind=kind, event_date=event_date, audience=audience,
        class_group_id=class_id, created_by=creator.id, start_time=start,
        end_time=end, venue=venue, description=description,
    ))


with app.app_context():
    if input("Add demo data to this database? Type YES: ").strip() != "YES":
        raise SystemExit("Cancelled.")

    group = db.session.get(ClassGroup, CLASS_ID)
    if group is None:
        raise SystemExit("Class 1 does not exist. Create it first.")
    hod = User.query.filter_by(role="HOD", status="ACTIVE").order_by(User.id).first()
    if hod is None:
        raise SystemExit("No HOD user found.")

    if not group.class_teacher_id:
        ct = (User.query.filter_by(login_id="teacher1").first()
              or User.query.filter_by(role="CLASS_TEACHER").first())
        if ct:
            group.class_teacher_id = ct.id

    # ---- students ----
    added = 0
    for i, name in enumerate(NAMES, start=1):
        reg = f"255001{i:02d}"
        if Student.query.filter_by(register_no=reg).first():
            continue
        user = ensure_user(reg, name, "STUDENT")
        db.session.add(Student(user_id=user.id, register_no=reg, class_group_id=group.id))
        added += 1
    db.session.flush()

    students = (Student.query.filter_by(class_group_id=group.id)
                .order_by(Student.register_no).all())
    profile = {}
    for i, s in enumerate(students):
        profile[s.id] = (ATTENDANCE_RATES[i % 12], ABILITIES[i % 12])
        if s.register_no == "25500172":
            profile[s.id] = (0.84, 0.72)

    # ---- one assignment per subject ----
    by_subject = {}
    for a in (TeachingAssignment.query
              .filter_by(class_group_id=group.id, is_active=True)
              .order_by(TeachingAssignment.id)):
        by_subject.setdefault(a.subject_id, a)
    plan = list(by_subject.values())
    if not plan:
        raise SystemExit("Class 1 has no teaching assignments. Run seed_assignments.py first.")

    # ---- attendance: last 15 school days ----
    sessions_added = 0
    for day in weekdays_back(15):
        for period, a in enumerate(plan, start=1):
            if AttendanceSession.query.filter_by(
                    assignment_id=a.id, session_date=day, period=period).first():
                continue
            sess = AttendanceSession(
                assignment_id=a.id, session_date=day, period=period, created_by=a.lecturer_id)
            db.session.add(sess)
            db.session.flush()
            for s in students:
                rate = profile[s.id][0]
                r = rng.random()
                status = "PRESENT" if r < rate else ("OD" if r < rate + 0.04 else "ABSENT")
                db.session.add(AttendanceRecord(session_id=sess.id, student_id=s.id, status=status))
            sessions_added += 1

    # ---- assessments and marks ----
    specs = [("Unit Test 1", "UNIT_TEST", 25, 18),
             ("Internal 1", "INTERNAL", 50, 9),
             ("Assignment 1", "ASSIGNMENT", 10, 5)]
    marks_added = 0
    for a in plan:
        for name, category, maximum, ago in specs:
            asm = Assessment.query.filter_by(assignment_id=a.id, name=name).first()
            if asm is None:
                asm = Assessment(
                    assignment_id=a.id, name=name, category=category, max_marks=maximum,
                    assessment_date=date.today() - timedelta(days=ago), created_by=a.lecturer_id)
                db.session.add(asm)
                db.session.flush()
            for s in students:
                if Mark.query.filter_by(assessment_id=asm.id, student_id=s.id).first():
                    continue
                if rng.random() < 0.03:
                    db.session.add(Mark(assessment_id=asm.id, student_id=s.id,
                                        marks_obtained=None, is_absent=True,
                                        entered_by=a.lecturer_id))
                else:
                    pct = min(1.0, max(0.05, profile[s.id][1] + rng.uniform(-0.12, 0.12)))
                    value = round(maximum * pct * 2) / 2
                    db.session.add(Mark(assessment_id=asm.id, student_id=s.id,
                                        marks_obtained=value, is_absent=False,
                                        entered_by=a.lecturer_id))
                marks_added += 1

    # ---- announcements ----
    lec = User.query.filter_by(login_id="lec1").first() or User.query.filter_by(role="LECTURER").first()
    announce("Welcome to ARETE Stay.Ahead",
             "Your attendance, marks, results and study plan are now in one place.", "ALL", hod)
    announce("Internal Test 2 timetable released",
             "Check the Exams and events page for dates, timings and venues.", "STUDENTS", hod)
    announce("Staff meeting on Friday",
             "All staff, please meet in the HOD room at 3:30 PM.", "STAFF", hod)
    if lec:
        announce("Python lab record submission",
                 "Submit your completed lab records before the next lab session.",
                 "CLASS", lec, group.id)

    # ---- schedule ----
    today = date.today()
    add_event("Internal Test 2", "EXAM", today + timedelta(days=6), "CLASS", hod, group.id,
              time(10, 0), time(12, 0), "Room 204", "Units 3 and 4")
    add_event("Model Exam", "EXAM", today + timedelta(days=20), "CLASS", hod, group.id,
              time(9, 30), time(12, 30), "Examination Hall")
    add_event("Tech Fest", "EVENT", today + timedelta(days=9), "ALL", hod,
              start=time(10, 0), end=time(16, 0), venue="Seminar Hall")
    add_event("Christmas Holiday", "HOLIDAY", date(2026, 12, 25), "ALL", hod)

    # ---- study goals for 25500172 ----
    me = User.query.filter_by(login_id="25500172").first()
    if me and not StudyGoal.query.filter_by(user_id=me.id).first():
        g1 = StudyGoal(user_id=me.id, title="Reach 85% attendance",
                       target_date=today + timedelta(days=30))
        g2 = StudyGoal(user_id=me.id, title="Score 80% in Python",
                       target_date=today + timedelta(days=21))
        db.session.add_all([g1, g2])
        db.session.flush()
        for title, due, done in [
            ("Attend every class this week", today + timedelta(days=5), True),
            ("Meet the class teacher about missed classes", today + timedelta(days=8), False),
            ("Finish Unit 3 notes", today + timedelta(days=4), True),
            ("Solve 20 practice programs", today + timedelta(days=10), False),
            ("Revise lab record", today + timedelta(days=14), False),
        ]:
            goal = g1 if "class" in title.lower() else g2
            db.session.add(StudyTask(goal_id=goal.id, title=title, due_date=due, is_done=done))

    db.session.commit()

    # ---- messages (these helpers commit themselves) ----
    teacher = db.session.get(User, group.class_teacher_id) if group.class_teacher_id else lec
    class_chat = messaging_service.ensure_class_group(group)
    if class_chat and teacher and not Message.query.filter_by(group_id=class_chat.id).first():
        messaging_service.send_group(
            teacher, class_chat, "Internal Test 2 is next week. Please revise Units 3 and 4.")
    if lec and me and not Message.query.filter_by(sender_id=lec.id, recipient_id=me.id).first():
        messaging_service.send_direct(
            lec, me, "Please meet me after class about your last assignment.")

    print("Done.")
    print(f"New students: {added} | new attendance sessions: {sessions_added} | new marks: {marks_added}")
    print(f"Demo students log in with their register number (255001xx) and: {DEMO_PASSWORD}")
    print("Use this only on a local demo database, never on a real one.")