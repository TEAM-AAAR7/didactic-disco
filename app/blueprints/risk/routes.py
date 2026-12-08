from flask import Blueprint, abort, render_template, request
from flask_login import current_user

from app.models import ClassGroup
from app.services import risk_service
from app.services.authorization import roles_required

risk_bp = Blueprint("risk", __name__, url_prefix="/risk")


def visible_classes():
    query = ClassGroup.query.filter_by(is_active=True)
    if current_user.role == "CLASS_TEACHER":
        query = query.filter(ClassGroup.class_teacher_id == current_user.id)
    return query.order_by(ClassGroup.batch.desc(), ClassGroup.semester).all()


@risk_bp.route("/")
@roles_required("HOD", "CLASS_TEACHER")
def index():
    classes = visible_classes()
    selected = None
    class_id = request.args.get("class_id", type=int)

    if class_id is not None:
        selected = next((c for c in classes if c.id == class_id), None)
        if selected is None:
            abort(404)
    elif classes:
        selected = classes[0]

    rows = risk_service.class_risk(selected.id) if selected else []
    counts = {
        "HIGH": sum(1 for r in rows if r["level"] == "HIGH"),
        "MEDIUM": sum(1 for r in rows if r["level"] == "MEDIUM"),
        "OK": sum(1 for r in rows if r["level"] == "OK"),
    }
    return render_template(
        "risk/index.html",
        classes=classes,
        selected=selected,
        rows=rows,
        counts=counts,
    )