import csv
import io
from datetime import date

from flask import Blueprint, Response, abort, render_template, request
from flask_login import current_user

from app.models import ClassGroup
from app.services import report_service
from app.services.authorization import roles_required

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")


def visible_classes():
    query = ClassGroup.query.filter_by(is_active=True)
    if current_user.role == "CLASS_TEACHER":
        query = query.filter(ClassGroup.class_teacher_id == current_user.id)
    return query.order_by(ClassGroup.batch.desc(), ClassGroup.semester).all()


@reports_bp.route("/")
@roles_required("HOD", "CLASS_TEACHER")
def index():
    return render_template(
        "reports/index.html",
        classes=visible_classes(),
        reports=report_service.REPORTS,
    )


@reports_bp.route("/<kind>/<int:class_id>")
@roles_required("HOD", "CLASS_TEACHER")
def view(kind, class_id):
    if kind not in report_service.REPORTS:
        abort(404)
    group = next((c for c in visible_classes() if c.id == class_id), None)
    if group is None:
        abort(404)

    title, builder = report_service.REPORTS[kind]
    headers, rows = builder(class_id)

    if request.args.get("format") == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(headers)
        for row in rows:
            writer.writerow([report_service.safe_cell(c) for c in row])
        filename = f"{kind}_class{class_id}_{date.today().isoformat()}.csv"
        return Response(
            "\ufeff" + buffer.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return render_template(
        "reports/view.html",
        kind=kind,
        title=title,
        group=group,
        headers=headers,
        rows=rows,
        today=date.today().strftime("%d %b %Y"),
    )