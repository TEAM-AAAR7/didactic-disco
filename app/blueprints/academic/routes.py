from flask import Blueprint, render_template

from app.extensions import db
from app.models import ClassGroup
from app.services.authorization import roles_required

academic_bp = Blueprint("academic", __name__, url_prefix="/academic")

@academic_bp.route("/classes")
@roles_required("HOD")
def classes():
    all_classes = ClassGroup.query.order_by(
        ClassGroup.batch.desc(), ClassGroup.semester, ClassGroup.section
    ).all()
    return render_template("academic/classes.html", classes=all_classes)