from datetime import datetime

from app.extensions import db


class RegistrationRequest(db.Model):
    """A sign-up waiting for approval. No login exists until it is approved."""

    __tablename__ = "registration_requests"

    id = db.Column(db.Integer, primary_key=True)
    register_no = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    class_group_id = db.Column(db.Integer, db.ForeignKey("class_groups.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    class_group = db.relationship("ClassGroup")
