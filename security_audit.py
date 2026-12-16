"""RBAC audit. Run: python security_audit.py
Each role uses its own client. No outer app context during requests."""
import csv
import sys

from app import create_app

ROLE_LOGINS = {
    "HOD": "hod001",
    "CLASS_TEACHER": "teacher1",
    "LECTURER": "lec1",
    "STUDENT": "25500172",
}
ROLES = list(ROLE_LOGINS)
STAFF = {"HOD", "CLASS_TEACHER", "LECTURER"}
ALL = set(ROLES)

# Edit this table to match your design. Key = blueprint name.
EXPECTED = {
    "admin": {"HOD"},
    "academic": {"HOD"},
    "students": {"HOD", "CLASS_TEACHER"},
    "teaching": {"HOD"},
    "attendance": {"CLASS_TEACHER", "LECTURER"},
    "marks": {"CLASS_TEACHER", "LECTURER"},
    "portal": {"STUDENT"},
    "risk": {"HOD", "CLASS_TEACHER"},
    "dashboard": ALL,
    "announcements": ALL,
    "reports": {"HOD", "CLASS_TEACHER"},
    "schedule": ALL,
    "goals": {"STUDENT"},
    "qr": ALL,
    "messages": ALL,
    "assignments": STAFF,
}
PUBLIC_BPS = {"auth", "static"}
OVERRIDES = {
    "/announcements/new": STAFF,
    "/schedule/new": STAFF,
    "/messages/groups/new": STAFF,
    "/students/import": {"HOD"},
    "/assignments/mine": {"STUDENT"},
}
RISKY = ("logout", "delete", "close", "reset", "archive", "remove", "open", "start")


def build_clients(app):
    ids = {}
    with app.app_context():
        from app.models import User
        for role, login in ROLE_LOGINS.items():
            u = User.query.filter_by(login_id=login).first()
            if u is None:
                sys.exit(f"User {login} for {role} not found")
            if u.role != role:
                sys.exit(f"{login} has role {u.role}, expected {role}")
            ids[role] = u.id
    clients = {"ANON": app.test_client()}
    for role, uid in ids.items():
        c = app.test_client()
        with c.session_transaction() as s:
            s["_user_id"] = str(uid)
            s["_fresh"] = True
        clients[role] = c
    return clients


def status(client, path):
    try:
        r = client.get(path, follow_redirects=False)
        code = r.status_code
        if code in (301, 302, 303, 307, 308):
            loc = r.headers.get("Location", "")
            return ("LOGIN" if "login" in loc.lower() else "REDIR"), r
        return str(code), r
    except Exception as e:
        return f"CRASH:{type(e).__name__}", None


def main():
    app = create_app()
    app.config["PROPAGATE_EXCEPTIONS"] = False
    clients = build_clients(app)

    # sanity checks
    s1, _ = status(clients["ANON"], "/")
    s2, _ = status(clients["HOD"], "/")
    s3, _ = status(clients["STUDENT"], "/risk/")
    print(f"SANITY anon /={s1} (want REDIR/LOGIN) | HOD /={s2} (want 200) | STUDENT /risk/={s3} (want 403)")
    if not (s1 in ("LOGIN", "REDIR") and s2 == "200" and s3 == "403"):
        print("SANITY FAILED - audit invalid, CSV not written.")
        print("Hint: if HOD / is not 200, check must_change_password or Flask-Login session protection.")
        sys.exit(2)

    routes, skipped = [], []
    for rule in sorted(app.url_map.iter_rules(), key=lambda r: r.rule):
        if "GET" not in rule.methods:
            continue
        bp = rule.endpoint.split(".")[0]
        if bp in PUBLIC_BPS:
            continue
        if rule.arguments:
            skipped.append(rule.rule)
            continue
        if any(w in rule.rule.lower() or w in rule.endpoint.lower() for w in RISKY):
            skipped.append(rule.rule)
            continue
        routes.append((rule.rule, rule.endpoint, bp))

    problems, rows = [], []
    for path, endpoint, bp in routes:
        exp = OVERRIDES.get(path) or EXPECTED.get(bp)
        row = {"path": path, "endpoint": endpoint}
        for who in ["ANON"] + ROLES:
            st, _ = status(clients[who], path)
            row[who] = st
            if st.startswith("CRASH") or st == "500":
                problems.append(f"CRASH   {who:13} {path} -> {st}")
            elif who == "ANON":
                if st == "200":
                    problems.append(f"PUBLIC  {who:13} {path}")
            elif exp is None:
                pass
            elif who in exp and st in ("403", "404", "LOGIN"):
                problems.append(f"DENIED  {who:13} {path} -> {st}")
            elif who not in exp and st == "200":
                problems.append(f"LEAK    {who:13} {path} -> 200")
        row["expected"] = "|".join(sorted(exp)) if exp else "UNDEFINED"
        rows.append(row)

    cols = ["path", "endpoint", "expected", "ANON"] + ROLES
    with open("RBAC_MATRIX.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    print(f"\n{'PATH':32}" + "".join(f"{c[:9]:>11}" for c in ["ANON"] + ROLES))
    for r in rows:
        print(f"{r['path']:32}" + "".join(f"{r[c]:>11}" for c in ["ANON"] + ROLES))

    undefined = sorted({r["endpoint"].split(".")[0] for r in rows if r["expected"] == "UNDEFINED"})
    if undefined:
        print("\nBlueprints with no EXPECTED entry:", ", ".join(undefined))
    print(f"\nSkipped (params or state-changing): {len(skipped)}")
    for s in skipped:
        print("  ", s)

    print("\nCONFIG")
    for k in ("SESSION_COOKIE_SAMESITE", "SESSION_COOKIE_HTTPONLY",
              "SESSION_COOKIE_SECURE", "MAX_CONTENT_LENGTH"):
        print(f"  {k} = {app.config.get(k)}")
    _, r = status(clients["ANON"], "/auth/login")
    if r is not None:
        for h in ("X-Content-Type-Options", "X-Frame-Options",
                  "Content-Security-Policy", "Referrer-Policy"):
            print(f"  header {h}: {r.headers.get(h, 'MISSING')}")

    print("\nPROBLEMS" if problems else "\nNo problems found.")
    for p in problems:
        print("  ", p)
    print("\nRBAC_MATRIX.csv written")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()