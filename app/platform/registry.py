
import sqlite3
from pathlib import Path

from config import INSTANCE_DIR

REGISTRY_PATH = INSTANCE_DIR / "platform_registry.db"


def initialize_registry():
    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(REGISTRY_PATH) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS colleges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                college_code TEXT NOT NULL UNIQUE,
                college_name TEXT NOT NULL,
                database_path TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL DEFAULT 'ACTIVE',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.commit()


def save_college(college_code, college_name, database_path):
    initialize_registry()

    with sqlite3.connect(REGISTRY_PATH) as connection:
        connection.execute("""
            INSERT INTO colleges (
                college_code, college_name, database_path
            )
            VALUES (?, ?, ?)
        """, (college_code, college_name, str(database_path)))
        connection.commit()


def find_college(college_code):
    initialize_registry()

    with sqlite3.connect(REGISTRY_PATH) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute("""
            SELECT * FROM colleges
            WHERE college_code = ? AND status = 'ACTIVE'
        """, (college_code,)).fetchone()

        return dict(row) if row else None
