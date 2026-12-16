"""Create personal archive tables safely in every registered ARETE SQLite database.
Run from the project root after applying the code patch. Existing records are untouched.
"""
import sqlite3
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine

from config import INSTANCE_DIR
from app import create_app
from app.extensions import db
from app.models.announcement import PersonalAnnouncementArchive
from app.models.messaging import DirectConversationPreference

app = create_app()

with app.app_context():
    registry = INSTANCE_DIR / "platform_registry.db"
    targets = []
    if registry.exists():
        with sqlite3.connect(registry) as conn:
            rows = conn.execute("SELECT database_path FROM colleges WHERE status = 'ACTIVE'").fetchall()
        targets.extend(Path(row[0]).resolve() for row in rows)

    # Also upgrade the legacy/default database if it exists.
    default_db = INSTANCE_DIR / "app.db"
    if default_db.exists():
        targets.append(default_db.resolve())

    tables = [DirectConversationPreference.__table__, PersonalAnnouncementArchive.__table__]
    upgraded = set()
    for path in targets:
        if path in upgraded or not path.is_file():
            continue
        upgraded.add(path)
        engine = create_engine(f"sqlite:///{path.as_posix()}", connect_args={"check_same_thread": False})
        try:
            db.metadata.create_all(bind=engine, tables=tables, checkfirst=True)
            print(f"UPGRADED: {path}")
        finally:
            engine.dispose()

    if not upgraded:
        raise SystemExit("No existing ARETE databases found. No changes made.")
    print(f"DONE: {len(upgraded)} database(s) upgraded. Existing data was preserved.")

