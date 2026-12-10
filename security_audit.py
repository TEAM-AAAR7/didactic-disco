import csv
import re
import subprocess
from pathlib import Path

from app import create_app
from app.models.user import User

app = create_app()
ROLE_USERS = {
    "HOD": "hod001",
    "CLASS_TEACHER": "teacher1",
    "LECTURER": "lec1",
    "STUDENT": "25500172",
}
STRING_PARAMS = {"kind": "attendance"}
PUBLIC_OK = ("/auth/login",)


def build_url(rule):
    url = rule.rule
    for m in re.finditer(r"<(?:(\w+):)?(\w+)>", rule.rule):
        converter, name = m.group(1), m.group(2)
        if converter == "int":
            value = "1"
        elif name in STRING_PARAMS:
            value = STRING_PARAMS[name]
        else:
            return None
        url = re.sub(r"<(?:\w+:)?" + name + ">", value, url)
    return url


print("=== CONFIGURATION CHECKS ===")
key = app.config.get("SECRET_KEY") or ""
weak = key.lower() in {"dev", "secret", "changeme", "change-me", "development", ""} or len(key) < 24
print("SECRET_KEY strong (24+ chars, not a default):", "NO  <-- FIX" if weak else "yes")
print("Session cookie HttpOnly:", app.config.get("SESSION_COOKIE_HTTPONLY"))
print("Session cookie SameSite:", app.config.get("SESSION_COOKIE_SAMESITE"))
csrf_on = any(
    "csrf" in (getattr(f, "__qualname__", "") + getattr(f, "__name__", "")).lower()
    for f in app.before_request_funcs.get(None, [])
)
print("CSRF protection active:", "yes" if csrf_on else "NOT FOUND  <-- CHECK")
run_text = Path("run.py").read_text(encoding="utf-8") if Path("run.py").exists() else ""
print("debug=True in run.py:", "YES (turn off for the demo)" if "debug=True" in run_text else "no")

gi = Path(".gitignore").read_text(encoding="utf-8") if Path(".gitignore").exists() else ""
for item in ("instance", "venv", ".env", "__pycache__", "*.db"):
    print(f".gitignore covers {item}:", "yes" if item in gi else "NO  <-- ADD")

tracked = subprocess.run(["git", "ls-files"], capture_output=True, text=True).stdout.splitlines()
risky = [f for f in tracked if re.search(r"\.(db|sqlite3?)$|^\.env$|^instance/", f)]
print("Database or .env files tracked by git:", risky or "none")

print("\n=== PASSWORD STORAGE ===")
with app.app_context():
    for u in User.query.all():
        h = getattr(u, "password_hash", None) or getattr(u, "password", None) or ""
        if not h.startswith(("scrypt:", "pbkdf2:", "argon2")):
            print("WEAK OR PLAIN PASSWORD STORAGE for", u.login_id)
    print("checked", User.query.count(), "users (anything weak is listed above)")

print("\n=== RBAC MATRIX (GET pages x roles) ===")
rows = []
with app.app_context():
    users = {r: User.query.filter_by(login_id=l).first() for r, l in ROLE_USERS.items()}
    for r, u in users.items():
        if u is None:
            print("Missing test user for", r, "- edit ROLE_USERS at the top of this file")
    routes = []
    for rule in app.url_map.iter_rules():
        if "GET" not in rule.methods or rule.endpoint == "static" or "logout" in rule.rule:
            continue
        url = build_url(rule)
        if url:
            routes.append(url)

    for url in sorted(set(routes)):
        row = {"url": url}
        try:
            row["ANON"] = app.test_client().get(url).status_code
        except Exception:
            row["ANON"] = "ERR"
        for role, u in users.items():
            if u is None:
                row[role] = "-"
                continue
            c = app.test_client()
            with c.session_transaction() as s:
                s["_user_id"] = str(u.id)
                s["_fresh"] = True
            try:
                row[role] = c.get(url).status_code
            except Exception:
                row[role] = "ERR"
        rows.append(row)

cols = ["url", "ANON", "HOD", "CLASS_TEACHER", "LECTURER", "STUDENT"]
print(f"{'url':44}" + "".join(f"{c:>15}" for c in cols[1:]))
for r in rows:
    print(f"{r['url']:44}" + "".join(f"{str(r[c]):>15}" for c in cols[1:]))

with open("RBAC_MATRIX.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)

print("\n=== PROBLEMS ===")
problems = 0
for r in rows:
    for c in cols[1:]:
        if r[c] in (500, "ERR"):
            print("CRASH   ", r["url"], "as", c, "->", r[c])
            problems += 1
    if r["ANON"] == 200 and not r["url"].startswith(PUBLIC_OK):
        print("PUBLIC  ", r["url"], "opens WITHOUT login")
        problems += 1
print("none" if not problems else f"{problems} problem(s) above")
print("\nSaved RBAC_MATRIX.csv (use it as evidence in your report).")