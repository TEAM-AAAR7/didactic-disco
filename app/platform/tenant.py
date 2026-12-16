
from pathlib import Path

from flask import abort, g, request, session
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from config import INSTANCE_DIR
from app.platform.registry import find_college

_engines = {}


def get_tenant_engine(college):
    database_path = Path(college["database_path"]).resolve()
    allowed_directory = (INSTANCE_DIR / "colleges").resolve()

    if allowed_directory not in database_path.parents:
        abort(403)

    if not database_path.is_file():
        abort(404)

    key = str(database_path)

    if key not in _engines:
        _engines[key] = create_engine(
            URL.create("sqlite", database=key),
            connect_args={"check_same_thread": False}
        )

    return _engines[key]


def resolve_tenant():
    college_code = None

    if request.endpoint == "auth.login" and request.method == "POST":
        college_code = request.form.get("college_code", "").strip().upper()
    else:
        college_code = session.get("college_code")

    if not college_code:
        return

    college = find_college(college_code)

    if not college:
        return

    g.college = college
    g.tenant_engine = get_tenant_engine(college)