from app import create_app
from app.models.user import User

app = create_app()
with app.app_context():
    for u in User.query.order_by(User.role, User.login_id):
        print(u.login_id, "|", u.name, "|", u.role, "|", u.status)