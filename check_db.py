from sqlalchemy import inspect

from app import create_app
from app.extensions import db

app = create_app()
with app.app_context():
    print(app.config["SQLALCHEMY_DATABASE_URI"])
    print(sorted(inspect(db.engine).get_table_names()))