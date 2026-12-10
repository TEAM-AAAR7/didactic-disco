import csv
import re
import subprocess
from pathlib import Path

from flask import session
from flask_login import login_user

from app import create_app
from app.models.user import User

app = create_app()
ROLE_USERS = {
    "HOD": "hod001",
    "CLASS_TEACHER": "teacher1",
    "LECTURER": "lec1",
    "STUDENT": "25500172",
}
STAFF = {"HOD", "CLASS_TEACHER", "LECTURER"}
# Longest matching prefix wins. Roles NOT listed must never get a 200.
RULES = [
    ("/admin/", {"HOD"}),
    ("/academic/", {"HOD"}),
    ("/students/", {"HOD"}),
    ("/teaching/", {"HOD"}),
    ("/risk/", {"HOD", "CLASS_TEACHER"}),
    ("/reports/", {"HOD", "CLASS_TEACHER"}),
    ("/marks/", {"LECTURER", "CLASS_TEACHER"}),
    ("/attendance/", {"LECTURER", "CLASS_TEACHER"}),
    ("/me/", {"STUDENT"}),
    ("/goals/", {"STUDENT"}),
    ("/announcements/new", STAFF),
    ("/announcements/1/viewers", STAFF),
    ("/schedule/new", STAFF),
    ("/messages/groups/new", STAFF),
]
STRING_PARAMS = {"kind": "attendance"}
PUBLIC_OK = ("/auth/login",)


def allowed_roles(url):
    best = None
    for prefix, roles in RULES:
        if url.startswith(prefix) and (best is None or len(prefix) > len(best[0])):
            best = (prefix, roles)
    return best[1] if best else None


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


def client_for(user):
    c = app.test_client()
    with app.test_request_context("/", environ_base=c.environ_base):
        login_user(user)
        data = dict(session)
    with c.session_transaction() as s:
        s.update(data)
    return c


print("=== CONFIGURATION CHECKS ===")
key = app.config.get("SECRET_KEY") or ""
weak = key.lower() in {"dev", "secret", "changeme", "change-me", "development", ""} or len(key) < 24
print("SECRET_KEY strong:", "NO  <-- FIX" if weak else "yes")
print("Session cookie HttpOnly:", app.config.get("SESSION_COOKIE_HTTPONLY"))
print("Session cookie SameSite:", app.config.get("SESSION_COOKIE_SAMESITE"), "(should be Lax)")
print("Max upload size:", app.config.get("MAX_CONTENT_LENGTH"))
print("Login session protection:", getattr(app.login_manager, "session_protection", None))
run_text = Path("run.py").read_text(encoding="utf-8") if Path("run.py").exists() else ""
print("debug=True in run.py:", "yes (for the demo use: flask run --host 0.0.0.0)" if "debug=True" in run_text else "no")
tracked = subprocess.run(["git", "ls-files"], capture_output=True, text=True).stdout.splitlines()
risky = [f for f in tracked if re.search(r"\.(db|sqlite3?)$|^\.env$|^instance/", f)]
print("Database or .env files tracked by git:", risky or "none")

print("\n=== RBAC MATRIX (GET pages x roles) ===")
rows = []
with app.app_context():
    users = {r: User.query.filter_by(login_id=l).first() for r, l in ROLE_USERS.items()}
    for r, u in users.items():
        if u is None:
            print("Missing test user for", r, "- edit ROLE_USERS at the top of this file")

    clients = {r: client_for(u) for r, u in users.items() if u is not None}
    if "HOD" in clients:
        probe = clients["HOD"].get("/")
        print("LOGIN CHECK: HOD GET / ->", probe.status_code, probe.headers.get("Location", ""))
        print("(200 means test logins work; a redirect shows where it is sending us)")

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
        for role in ROLE_USERS:
            c = clients.get(role)
            if c is None:
                row[role] = "-"
                continue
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
    for role in ROLE_USERS:
        if r[role] in (500, "ERR"):
            print("CRASH   ", r["url"], "as", role, "->", r[role])
            problems += 1
    if r["ANON"] == 200 and not r["url"].startswith(PUBLIC_OK):
        print("PUBLIC  ", r["url"], "opens WITHOUT login")
        problems += 1
    allowed = allowed_roles(r["url"])
    if allowed:
        for role in ROLE_USERS:
            if role not in allowed and r[role] == 200:
                print("LEAK    ", r["url"], "opens for", role, "(not expected)")
                problems += 1
            if role in allowed and r[role] == 403:
                print("DENIED  ", r["url"], "blocked for", role, "(expected to open)")
                problems += 1
print("none" if not problems else f"{problems} problem(s) above")
print("\nSaved RBAC_MATRIX.csv (use it as evidence in your report).")