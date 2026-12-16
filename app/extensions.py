
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect

from app.platform.tenant_session import TenantSession

db = SQLAlchemy(
    session_options={"class_": TenantSession}
)

migrate = Migrate()
login_manager = LoginManager()
csrf = CSRFProtect()
