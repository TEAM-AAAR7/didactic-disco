# ARETE_Stay.Ahead

Academic performance, attendance, student planning and monitoring platform.
Diploma in Information Technology final-year capstone, 2026.

**Team:** S. Ragavan, K. Asan Mohaideen, S. Ajay, S. Ahmed

ARETE stands for excellence, continuous improvement and pursuing one's potential.
Stay.Ahead stands for proactive planning, consistency and preparation instead of last-minute reaction.

## Features
- Role-based access (strict backend RBAC): HOD, Class Teacher, Lecturer, Student
- Standard attendance and secure token-based QR attendance (rotating QR, server-validated)
- Assessments, marks, GPA / CGPA and grade calculation
- Rule-based academic risk flags
- Role dashboards, announcements, exam/event schedule (archive, never delete)
- Messaging and class groups, student study goals and tasks
- Printable reports and CSV export (formula-injection protected)

## Tech stack
Python 3.12, Flask (Blueprints, SQLAlchemy, Flask-Migrate, Flask-Login, CSRFProtect),
Jinja2, Bootstrap 5, SQLite (portable to MySQL/PostgreSQL), segno (QR).

## Setup (Windows PowerShell)
```powershell
git clone [https://github.com/TEAM-AAAR7/didactic-disco.git](https://github.com/TEAM-AAAR7/didactic-disco.git)
cd didactic-disco
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
flask db upgrade
```

Seed data (optional, for demo):
```powershell
python seed_academic.py
python seed_assignments.py
python seed_demo.py
```

Run:
```powershell
python -m compileall app
python run.py
```
Open http://127.0.0.1:5000

For the QR test on other devices on the same network:
```powershell
flask run --host 0.0.0.0
```
Do not use debug mode when listening on 0.0.0.0.

## Helper scripts
| Script | Purpose |
|--------|---------|
| set_password.py `<login_id>` | Set a user's password |
| list_users.py | List all users |
| add_team.py | Create the team's student accounts |
| security_audit.py | RBAC audit, writes RBAC_MATRIX.csv |
| audit_idor.py | IDOR audit, writes IDOR_MATRIX.csv |

## Security summary
Server-side validation, CSRF protection, session cookies (HttpOnly, SameSite Lax),
account lockout (5 failed attempts, 15 minutes), forced password change after reset,
administrator-assisted password recovery, other users' records return 404.

## Future scope
Biometric attendance, email/OTP self-service password reset, Content-Security-Policy hardening.