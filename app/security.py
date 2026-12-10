from datetime import timedelta

from flask import render_template, request
from flask_login import current_user

from app.extensions import db


def init_security(app):
    app.config.setdefault("SESSION_COOKIE_HTTPONLY", True)
    app.config.setdefault("SESSION_COOKIE_SAMESITE", "Lax")
    app.config.setdefault("PERMANENT_SESSION_LIFETIME", timedelta(hours=8))
    app.config.setdefault("MAX_CONTENT_LENGTH", 2 * 1024 * 1024)  # 2 MB, enough for CSV import

    @app.after_request
    def add_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        if not request.path.startswith("/static") and current_user.is_authenticated:
            # stops the browser Back button showing private pages after logout
            response.headers["Cache-Control"] = "no-store"
        return response

    def page(code, title, message):
        return render_template("errors/error.html", code=code, title=title, message=message), code

    @app.errorhandler(403)
    def forbidden(e):
        return page(403, "Access denied", "You do not have permission to open this page.")

    @app.errorhandler(404)
    def not_found(e):
        return page(404, "Page not found", "That page does not exist, or it is not available to you.")

    @app.errorhandler(413)
    def too_large(e):
        return page(413, "File too large", "The file you uploaded is larger than 2 MB.")

    @app.errorhandler(500)
    def server_error(e):
        db.session.rollback()
        return page(500, "Something went wrong", "The error has been logged. Please try again.")