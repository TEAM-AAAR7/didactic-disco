import hashlib
import secrets
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import AttendanceRecord, AttendanceSession, QrToken, QrWindow, Student
from app.models.user import User

TOKEN_TTL_SECONDS = 45


def now():
    return datetime.now(timezone.utc)


def aware(value):
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _hash(raw):
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def is_live(window):
    return window.is_open and now() < aware(window.closes_at)


def seconds_left(window):
    if not window.is_open:
        return 0
    return max(0, int((aware(window.closes_at) - now()).total_seconds()))


def class_students(assignment):
    return (
        Student.query.join(User, Student.user_id == User.id)
        .filter(
            Student.class_group_id == assignment.class_group_id,
            User.status == "ACTIVE",
        )
        .all()
    )


def counts(window):
    total = len(class_students(window.attendance_session.assignment))
    scanned = AttendanceRecord.query.filter_by(
        session_id=window.session_id, status="PRESENT"
    ).count()
    return scanned, total


def close_window(window):
    """Close the window and mark everyone who did not scan as Absent."""
    if not window.is_open:
        return
    window.is_open = False
    have = {
        r.student_id
        for r in AttendanceRecord.query.filter_by(session_id=window.session_id).all()
    }
    for student in class_students(window.attendance_session.assignment):
        if student.id not in have:
            db.session.add(
                AttendanceRecord(
                    session_id=window.session_id, student_id=student.id, status="ABSENT"
                )
            )
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()


def close_if_expired(window):
    if window.is_open and not is_live(window):
        close_window(window)


def open_window(assignment, period, minutes, user):
    session = AttendanceSession.query.filter_by(
        assignment_id=assignment.id, session_date=date.today(), period=period
    ).first()
    if session is None:
        session = AttendanceSession(
            assignment_id=assignment.id,
            session_date=date.today(),
            period=period,
            created_by=user.id,
        )
        db.session.add(session)
        db.session.flush()

    live = QrWindow.query.filter_by(session_id=session.id, is_open=True).first()
    if live is not None:
        if is_live(live):
            db.session.commit()
            return live
        close_window(live)

    window = QrWindow(
        session_id=session.id,
        opened_by=user.id,
        closes_at=now() + timedelta(minutes=minutes),
    )
    db.session.add(window)
    db.session.commit()
    return window


def issue_token(window):
    QrToken.query.filter(
        QrToken.window_id == window.id, QrToken.expires_at < now()
    ).delete()
    raw = secrets.token_urlsafe(24)
    expires = min(
        now() + timedelta(seconds=TOKEN_TTL_SECONDS), aware(window.closes_at)
    )
    db.session.add(
        QrToken(window_id=window.id, token_hash=_hash(raw), expires_at=expires)
    )
    db.session.commit()
    return raw, max(0, int((expires - now()).total_seconds()))


def find_valid(raw):
    token = QrToken.query.filter_by(token_hash=_hash(raw)).first()
    if token is None or now() >= aware(token.expires_at):
        return None
    window = token.window
    if not is_live(window):
        return None
    return window


def mark_present(window, student):
    existing = AttendanceRecord.query.filter_by(
        session_id=window.session_id, student_id=student.id
    ).first()
    if existing:
        return False, f"You are already marked {existing.status.title()} for this period."
    db.session.add(
        AttendanceRecord(
            session_id=window.session_id, student_id=student.id, status="PRESENT"
        )
    )
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return False, "You are already marked for this period."
    return True, "Your attendance has been recorded as Present."