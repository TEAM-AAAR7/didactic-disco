# ARETE_Stay.Ahead - handoff (10 Dec 2026, evening)

Act as my Principal Architect, Designer, DB/Security Engineer and Technical Mentor.
Diploma in IT capstone, deadline 31 Dec 2026. I am K. Asan Mohaideen, the only
active developer (team: S. Ragavan, S. Ajay, S. Ahmed). ALL FEATURES ARE BUILT. We are in FEATURE FREEZE:
only security checks, bug fixes, testing and documents.

## How to work with me
- Complete paste-ready files. State the full file path and NEW or REPLACE before every file.
- Windows PowerShell + VS Code + Git. After each change I run `python -m compileall app` and `python run.py`.
- Never guess my code. To edit a file you have not seen, ask me to run `Get-Content <path>`,
  or give a `patch_xxx.py` (str.replace, refuses unless the anchor appears exactly once, prints "ok", I delete it).
- One task = one branch; commit, merge to main, push. Short replies, no over-engineering.
- Offer 2-3 options with a recommended default so I can answer in one word.
- My internet sometimes fails on `git push`; I retry later.
- English with some Tanglish is fine. Never ask for passwords.

## Stack and layout
Python 3.12, Flask (Blueprints, SQLAlchemy, Flask-Migrate, Flask-Login, CSRFProtect), Jinja2,
Bootstrap 5 + app/static/css/arete.css, SQLite (portable), segno. Repo TEAM-AAAR7/didactic-disco, main.
16 blueprints in app/blueprints/<name>/routes.py, 10 services in app/services/, 20 tables in app/models/.
Roles: HOD, CLASS_TEACHER, LECTURER, STUDENT via @roles_required. Other users' records return 404.

## Done
- RBAC audit fixed and valid: security_audit.py, RBAC_MATRIX.csv (26 GET routes, 0 problems).
- IDOR audit: audit_idor.py, IDOR_MATRIX.csv (24 tests, all pass).
- app/security.py uses app.config.update; SameSite Lax verified.
- add_team.py run: S. Ragavan 25500178 and S. Ajay 25500170 created; S. Ahmed 25500169 already existed.
- TEST_CHECKLIST.md and README.md committed. All pushed; main at 90efd46 or later.

## Remaining (in order)
3. Click-through of all 4 roles (TEST_CHECKLIST.md A-D, F) - in progress; phone QR test (E) at home
   (phones are banned at college); mobile layout and dark mode.
4. Production-style run (`flask run --host 0.0.0.0`, NO debug), strong passwords, remove or ignore helper scripts.
5. Confirm real GPA GRADE_SCALE and risk thresholds with my HOD, then update the constants.
6. Documents: SRS, ER diagram (20 tables), project report, test cases, screenshots, daily work log (Google Forms to HOD).
7. Optional: team credits / About page.
Future scope: biometric attendance, email/OTP reset, CSP hardening, HTTPS.

## Known notes
- No CSP header (deliberately skipped). SESSION_COOKIE_SECURE False for HTTP LAN demo.
- Firewall rule "ARETE 5000" was removed; re-create (admin PowerShell) only for the home phone test.
- Assumed grade scale and risk thresholds are placeholders until the HOD confirms.

Reply "ready", then give me the next exact step.
## Update 14 Dec 2026 (late)
- Branch feature/schedule-attendance-fixes (commit 66efed5), pushed, NOT merged to main, NOT browser-tested.
- main = verified version (c5b6b94): audits pass (RBAC 0 problems, IDOR 24/24), fresh-install tested, setup.bat / start.bat / setup_clean.bat / create_admin.py exist.
- On the branch: schedule duplicate and venue-clash check, schedule edit, student edit and search, motion.css, polish.css, polish.js, first_name filter for dashboard greetings, QR box size fix, admin flash comma fix.
- Untested on the branch: schedule clash cases, /schedule/<id>/edit, /students/<id>/edit, first-name greeting, login animation.
- Next: finish the login page redesign (bigger form, iOS-style liquid ripple and glow), edit forms for users/classes/subjects/teaching assignments, HOD-only password reset, class teacher adds students (own class only).
- Later: dashboard widget choice, start-of-day briefing card, re-auth for sensitive pages plus idle timeout, profile pictures, homework module (decide: teaching assignment vs homework).
- Deferred: audio messages (needs HTTPS), multiple organizations.
- Rules: after each change run python -m compileall app, python security_audit.py, python audit_idor.py. Merge to main only after a browser test.
