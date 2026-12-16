
import secrets
import uuid
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.engine import URL

from app.extensions import db
from app.models.user import User
import app.models

from config import INSTANCE_DIR
from app.platform.registry import save_college


COLLEGES_DIR = INSTANCE_DIR / "colleges"


def provision_college(college_name, principal_login_id,
                      principal_name, principal_email, password):

    COLLEGES_DIR.mkdir(parents=True, exist_ok=True)

    college_code = "ARETE-" + secrets.token_hex(3).upper()
    database_path = COLLEGES_DIR / f"{uuid.uuid4().hex}.db"

    engine = create_engine(
        URL.create("sqlite", database=str(database_path)),
        connect_args={"check_same_thread": False}
    )

    try:
        # Create the complete academic schema in a new database.
        db.Model.metadata.create_all(engine)

        Session = sessionmaker(bind=engine)

        with Session() as session:
            principal = User(
                login_id=principal_login_id,
                name=principal_name,
                email=principal_email,
                role="PRINCIPAL",
                status="ACTIVE",
                must_change_password=0
            )

            principal.set_password(password)

            session.add(principal)
            session.commit()

        # Register the college only after its database is ready.
        save_college(
            college_code,
            college_name,
            database_path
        )

        return {
            "college_code": college_code,
            "database_path": str(database_path)
        }

    except Exception:
        engine.dispose()

        if database_path.exists():
            database_path.unlink()

        raise

    finally:
        engine.dispose()
