from datetime import date

from sqlalchemy import and_, or_

from app.models import ScheduleEvent, Student
from app.services import announcement_service


def visible_events(user, view="upcoming"):
    if view == "archived":
        query = ScheduleEvent.query.filter_by(is_active=False)
        if user.role != "HOD":
            query = query.filter(ScheduleEvent.created_by == user.id)
        return query.order_by(ScheduleEvent.event_date.desc())

    query = ScheduleEvent.query.filter_by(is_active=True)
    if user.role == "STUDENT":
        student = Student.query.filter_by(user_id=user.id).first()
        class_id = student.class_group_id if student else -1
        query = query.filter(
            or_(
                ScheduleEvent.audience.in_(("ALL", "STUDENTS")),
                and_(ScheduleEvent.audience == "CLASS", ScheduleEvent.class_group_id == class_id),
            )
        )
    elif user.role != "HOD":
        class_ids = [c.id for c in announcement_service.postable_classes(user)]
        conditions = [
            ScheduleEvent.audience.in_(("ALL", "STAFF")),
            ScheduleEvent.created_by == user.id,
        ]
        if class_ids:
            conditions.append(
                and_(ScheduleEvent.audience == "CLASS", ScheduleEvent.class_group_id.in_(class_ids))
            )
        query = query.filter(or_(*conditions))

    today = date.today()
    if view == "past":
        return query.filter(ScheduleEvent.event_date < today).order_by(ScheduleEvent.event_date.desc())
    return query.filter(ScheduleEvent.event_date >= today).order_by(
        ScheduleEvent.event_date, ScheduleEvent.start_time
    )