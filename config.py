
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# Load settings belonging to this particular installation.
load_dotenv(BASE_DIR / ".env", override=False)

INSTANCE_DIR = Path(
    os.getenv("ARETE_INSTANCE_DIR", str(BASE_DIR / "instance"))
).resolve()

INSTANCE_DIR.mkdir(parents=True, exist_ok=True)


def get_secret_key():
    configured_key = os.getenv("SECRET_KEY")

    if configured_key:
        return configured_key

    # Keep the generated key persistent across restarts.
    key_file = INSTANCE_DIR / "secret_key"

    if key_file.exists():
        return key_file.read_text(encoding="utf-8").strip()

    new_key = secrets.token_hex(32)
    key_file.write_text(new_key, encoding="utf-8")

    return new_key


class Config:
    SECRET_KEY = get_secret_key()

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(INSTANCE_DIR / 'app.db').as_posix()}"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False
