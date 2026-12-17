from app.extensions import db


class UserPreference(db.Model):
    __tablename__ = "user_preferences"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    layout = db.Column(db.Text, nullable=False, default="{}")