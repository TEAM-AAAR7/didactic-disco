from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from app.models import StudyGoal, StudyTask
from app.models.study import utcnow
from app.services.authorization import roles_required

goals_bp = Blueprint("goals", __name__, url_prefix="/goals")

MAX_GOALS = 50
MAX_TASKS = 100


@goals_bp.app_context_processor
def helpers():
    def my_open_tasks(limit=3):
        if not current_user.is_authenticated or current_user.role != "STUDENT":
            return []
        return (
            StudyTask.query.join(StudyGoal, StudyTask.goal_id == StudyGoal.id)
            .filter(
                StudyGoal.user_id == current_user.id,
                StudyGoal.is_active.is_(True),
                StudyTask.is_done.is_(False),
            )
            .order_by(StudyTask.due_date.is_(None), StudyTask.due_date)
            .limit(limit)
            .all()
        )

    return {"my_open_tasks": my_open_tasks}


def parse_date(raw):
    raw = (raw or "").strip()
    return date.fromisoformat(raw) if raw else None


def own_goal_or_404(goal_id):
    goal = db.session.get(StudyGoal, goal_id)
    if goal is None or goal.user_id != current_user.id or not goal.is_active:
        abort(404)
    return goal


@goals_bp.route("/")
@roles_required("STUDENT")
def index():
    goals = (
        StudyGoal.query.filter_by(user_id=current_user.id, is_active=True)
        .order_by(StudyGoal.created_at.desc())
        .all()
    )
    return render_template("goals/index.html", goals=goals, today=date.today())


@goals_bp.route("/new", methods=["POST"])
@roles_required("STUDENT")
def new_goal():
    title = request.form.get("title", "").strip()
    try:
        target = parse_date(request.form.get("target_date"))
    except ValueError:
        flash("Enter a valid target date.", "danger")
        return redirect(url_for("goals.index"))

    if not title or len(title) > 120:
        flash("Goal title is required (maximum 120 characters).", "danger")
    elif StudyGoal.query.filter_by(user_id=current_user.id, is_active=True).count() >= MAX_GOALS:
        flash(f"You can have at most {MAX_GOALS} active goals. Archive some first.", "danger")
    else:
        db.session.add(StudyGoal(user_id=current_user.id, title=title, target_date=target))
        db.session.commit()
        flash("Goal added.", "success")
    return redirect(url_for("goals.index"))


@goals_bp.route("/<int:goal_id>/task", methods=["POST"])
@roles_required("STUDENT")
def add_task(goal_id):
    goal = own_goal_or_404(goal_id)
    title = request.form.get("title", "").strip()
    try:
        due = parse_date(request.form.get("due_date"))
    except ValueError:
        flash("Enter a valid due date.", "danger")
        return redirect(url_for("goals.index"))

    if not title or len(title) > 160:
        flash("Task title is required (maximum 160 characters).", "danger")
    elif len(goal.tasks) >= MAX_TASKS:
        flash(f"A goal can have at most {MAX_TASKS} tasks.", "danger")
    else:
        db.session.add(StudyTask(goal_id=goal.id, title=title, due_date=due))
        db.session.commit()
    return redirect(url_for("goals.index"))


@goals_bp.route("/task/<int:task_id>/toggle", methods=["POST"])
@roles_required("STUDENT")
def toggle_task(task_id):
    task = db.session.get(StudyTask, task_id)
    if task is None or task.goal.user_id != current_user.id or not task.goal.is_active:
        abort(404)
    task.is_done = not task.is_done
    task.completed_at = utcnow() if task.is_done else None
    db.session.commit()
    return redirect(url_for("goals.index"))


@goals_bp.route("/<int:goal_id>/archive", methods=["POST"])
@roles_required("STUDENT")
def archive(goal_id):
    goal = own_goal_or_404(goal_id)
    goal.is_active = False
    db.session.commit()
    flash("Goal archived.", "success")
    return redirect(url_for("goals.index"))