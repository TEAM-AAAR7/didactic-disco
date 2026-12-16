
from flask import Flask, request, redirect, url_for
from flask_login import current_user

from config import Config
from app.extensions import db, migrate, login_manager, csrf
from app.models.user import User

from app.blueprints.auth.routes import auth_bp
from app.blueprints.dashboard.routes import dashboard_bp
from app.blueprints.admin.routes import admin_bp
from app.blueprints.academic.routes import academic_bp
from app.blueprints.students.routes import students_bp
from app.blueprints.teaching.routes import teaching_bp
from app.blueprints.attendance.routes import attendance_bp
from app.blueprints.marks.routes import marks_bp
from app.blueprints.portal.routes import portal_bp
from app.blueprints.risk.routes import risk_bp
from app.blueprints.announcements.routes import announcements_bp
from app.blueprints.reports.routes import reports_bp
from app.blueprints.schedule.routes import schedule_bp
from app.blueprints.goals.routes import goals_bp
from app.blueprints.qr.routes import qr_bp
from app.blueprints.messages.routes import messages_bp
from app.blueprints.registration.routes import registration_bp
from app.security import init_security
from app.blueprints.registration.college_routes import college_registration_bp
from app.platform.tenant import resolve_tenant


def create_app(config_class=Config):
    app = Flask(__name__)

    app.config.from_object(config_class)

    db.init_app(app)

    @app.template_filter("first_name")
    def first_name(full_name):
        parts = (full_name or "").split()
        while len(parts) > 1 and parts[0].endswith("."):
            parts.pop(0)
        return parts[0] if parts else ""

    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.login"

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(academic_bp)
    app.register_blueprint(students_bp)
    app.register_blueprint(teaching_bp)
    app.register_blueprint(risk_bp)
    app.register_blueprint(announcements_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(schedule_bp)
    app.register_blueprint(goals_bp)
    app.register_blueprint(qr_bp)
    app.register_blueprint(messages_bp)
    app.register_blueprint(registration_bp)
    app.register_blueprint(college_registration_bp)

    init_security(app)

    app.register_blueprint(marks_bp)
    app.register_blueprint(attendance_bp)
    app.register_blueprint(portal_bp)

    @app.before_request
    def force_password_change():
        if current_user.is_authenticated and current_user.must_change_password:
            allowed = ("auth.change_password", "auth.logout", "static")
            if request.endpoint and request.endpoint not in allowed:
                return redirect(url_for("auth.change_password"))

    @app.context_processor
    def inject_dashboard_helpers():
        def hod_stats():
            from app.models import (
                ClassGroup,
                Student,
                Subject,
                TeachingAssignment,
            )

            return {
                "students": Student.query.count(),
                "classes": ClassGroup.query.filter_by(is_active=True).count(),
                "subjects": Subject.query.filter_by(is_active=True).count(),
                "assignments": TeachingAssignment.query.filter_by(
                    is_active=True
                ).count(),
            }

        return {"hod_stats": hod_stats}

        app.before_request_funcs.setdefault(None, []).insert(
        0, resolve_tenant
    )

        from app.platform.tenant import resolve_tenant

    # Resolve the college database before authentication and other requests.
    app.before_request_funcs.setdefault(None, []).insert(0, resolve_tenant)

    
    return app