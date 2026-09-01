from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import functools
import database

student_bp = Blueprint("student", __name__)

def student_login_required(f):
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Unauthorized. Please log in."}), 401
        return f(*args, **kwargs)
    return decorated_function

def get_current_student_id():
    return session.get("user_id", 1)

# --- VIEWS (Jinja2 Rendered Pages) ---
@student_bp.route("/")
def index():
    return render_template("student/dashboard.html")

@student_bp.route("/study-plan")
def study_plan_page():
    return render_template("student/study_plan.html")

@student_bp.route("/subjects")
def subjects_page():
    return render_template("student/subjects.html")

@student_bp.route("/tasks")
def tasks_page():
    return render_template("student/tasks.html")

@student_bp.route("/countdowns")
def countdowns_page():
    return render_template("student/countdowns.html")

@student_bp.route("/analytics")
def analytics_page():
    return render_template("student/analytics.html")

@student_bp.route("/login", methods=["GET"])
def login_view():
    return render_template("auth/login.html")

@student_bp.route("/register", methods=["GET"])
def register_view():
    return render_template("auth/register.html")


# --- STUDENT AUTH API ---
@student_bp.route("/api/register", methods=["POST"])
def register():
    data = request.json or {}
    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not name or not email or not password:
        return jsonify({"error": "All fields are required"}), 400

    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM students WHERE email = ?", (email,))
    if cursor.fetchone():
        conn.close()
        return jsonify({"error": "Email is already registered"}), 400

    pass_hash = generate_password_hash(password)
    cursor.execute("""
        INSERT INTO students (name, email, password_hash, is_admin, status)
        VALUES (?, ?, ?, 0, 'active');
    """, (name, email, pass_hash))
    conn.commit()
    student_id = cursor.lastrowid
    conn.close()

    session["user_id"] = student_id
    session["user_name"] = name
    session["is_admin"] = 0

    return jsonify({"message": "Registration successful", "student": {"id": student_id, "name": name, "email": email}})

@student_bp.route("/api/login", methods=["POST"])
def login():
    data = request.json or {}
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, email, password_hash, is_admin, status, target_daily_hours FROM students WHERE email = ?", (email,))
    user = cursor.fetchone()
    conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    if user["status"] == "inactive":
        return jsonify({"error": "Your account has been deactivated. Please contact platform support."}), 403

    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    session["is_admin"] = user["is_admin"]

    return jsonify({
        "message": "Login successful",
        "student": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "is_admin": user["is_admin"],
            "target_daily_hours": user["target_daily_hours"]
        }
    })

@student_bp.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out successfully"})

@student_bp.route("/api/user/me", methods=["GET"])
def current_user():
    student_id = session.get("user_id")
    if not student_id:
        student_id = 1
        session["user_id"] = 1
        session["user_name"] = "Alex Student"
        session["is_admin"] = 0

    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, email, is_admin, status, target_daily_hours FROM students WHERE id = ?", (student_id,))
    user = cursor.fetchone()
    conn.close()

    if not user:
        return jsonify({"error": "User not found"}), 404

    return jsonify({
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "is_admin": user["is_admin"],
        "status": user["status"],
        "target_daily_hours": user["target_daily_hours"]
    })


# --- SUBJECT PRESETS AUTOCOMPLETE API ---
@student_bp.route("/api/presets", methods=["GET"])
def get_presets():
    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, default_difficulty, category FROM subject_presets ORDER BY name ASC;")
    presets = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify(presets)


# --- SUBJECTS CRUD ---
@student_bp.route("/api/subjects", methods=["GET"])
def get_subjects():
    student_id = get_current_student_id()
    conn = database.get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT s.id, s.student_id, s.subject as name, s.total_units, s.difficulty, s.exam_date, s.color,
               COUNT(t.id) as total_tasks,
               SUM(CASE WHEN t.status = 'completed' THEN 1 ELSE 0 END) as completed_tasks
        FROM subjects s
        LEFT JOIN tasks t ON s.id = t.subject_id
        WHERE s.student_id = ?
        GROUP BY s.id
        ORDER BY s.exam_date ASC;
    """, (student_id,))
    
    rows = cursor.fetchall()
    conn.close()

    subjects = []
    for r in rows:
        t_total = r["total_tasks"] or 0
        t_comp = r["completed_tasks"] or 0
        pct = round((t_comp / t_total * 100)) if t_total > 0 else 0
        
        subjects.append({
            "id": r["id"],
            "name": r["name"],
            "total_units": r["total_units"],
            "difficulty": r["difficulty"],
            "exam_date": r["exam_date"],
            "color": r["color"],
            "total_tasks": t_total,
            "completed_tasks": t_comp,
            "progress_pct": pct
        })

    return jsonify(subjects)

@student_bp.route("/api/subjects", methods=["POST"])
def add_subject():
    student_id = get_current_student_id()
    data = request.json or {}
    name = data.get("name", "").strip()
    total_units = int(data.get("total_units", 5))
    difficulty = int(data.get("difficulty", 3))
    exam_date = data.get("exam_date", "")
    color = data.get("color", "#06b6d4")

    if not name or not exam_date:
        return jsonify({"error": "Subject name and exam date are required"}), 400

    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO subjects (student_id, subject, total_units, difficulty, exam_date, color)
        VALUES (?, ?, ?, ?, ?, ?);
    """, (student_id, name, total_units, difficulty, exam_date, color))
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()

    return jsonify({"message": "Subject added", "id": new_id}), 201

@student_bp.route("/api/subjects/<int:subject_id>", methods=["DELETE"])
def delete_subject(subject_id):
    student_id = get_current_student_id()
    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM subjects WHERE id = ? AND student_id = ?", (subject_id, student_id))
    conn.commit()
    conn.close()
    return jsonify({"message": "Subject deleted"})


# --- TASKS CRUD ---
@student_bp.route("/api/tasks", methods=["GET"])
def get_tasks():
    student_id = get_current_student_id()
    subject_id = request.args.get("subject_id")
    
    conn = database.get_db()
    cursor = conn.cursor()

    query = """
        SELECT t.id, t.subject_id, t.task as title, t.estimated_hours, t.deadline, t.status, t.completed_at, t.created_at,
               s.subject as subject_name, s.color as subject_color, s.difficulty, s.exam_date
        FROM tasks t
        JOIN subjects s ON t.subject_id = s.id
        WHERE s.student_id = ?
    """
    params = [student_id]

    if subject_id:
        query += " AND t.subject_id = ?"
        params.append(subject_id)

    query += " ORDER BY t.status ASC, t.deadline ASC, t.id DESC"

    cursor.execute(query, tuple(params))
    rows = cursor.fetchall()
    conn.close()

    tasks = [dict(r) for r in rows]
    return jsonify(tasks)

@student_bp.route("/api/tasks", methods=["POST"])
def add_task():
    data = request.json or {}
    subject_id = data.get("subject_id")
    title = data.get("title", "").strip()
    estimated_hours = float(data.get("estimated_hours", 1.0))
    deadline = data.get("deadline", "")

    if not subject_id or not title:
        return jsonify({"error": "Subject and task title are required"}), 400

    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO tasks (subject_id, task, estimated_hours, deadline)
        VALUES (?, ?, ?, ?);
    """, (subject_id, title, estimated_hours, deadline))
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()

    return jsonify({"message": "Task created", "id": new_id}), 201

@student_bp.route("/api/tasks/<int:task_id>/toggle", methods=["PATCH"])
def toggle_task(task_id):
    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT status FROM tasks WHERE id = ?", (task_id,))
    task = cursor.fetchone()

    if not task:
        conn.close()
        return jsonify({"error": "Task not found"}), 404

    new_status = "completed" if task["status"] == "pending" else "pending"
    completed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if new_status == "completed" else None

    cursor.execute("""
        UPDATE tasks SET status = ?, completed_at = ? WHERE id = ?
    """, (new_status, completed_at, task_id))
    conn.commit()
    conn.close()

    return jsonify({"message": "Task status updated", "status": new_status})

@student_bp.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Task deleted"})


# --- AUTOMATIC STUDY PLAN GENERATOR ENGINE ⭐ ---
@student_bp.route("/api/study-plan", methods=["GET"])
def generate_study_plan():
    student_id = get_current_student_id()
    conn = database.get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT target_daily_hours FROM students WHERE id = ?", (student_id,))
    student = cursor.fetchone()
    daily_budget = student["target_daily_hours"] if student else 3.5

    cursor.execute("""
        SELECT t.id, t.subject_id, t.task as title, t.estimated_hours, t.deadline, t.status,
               s.subject as subject_name, s.difficulty, s.exam_date, s.color as subject_color, s.total_units
        FROM tasks t
        JOIN subjects s ON t.subject_id = s.id
        WHERE s.student_id = ?
    """, (student_id,))
    all_tasks = [dict(r) for r in cursor.fetchall()]
    conn.close()

    now = datetime.now()
    total_tasks = len(all_tasks)
    completed_tasks = sum(1 for t in all_tasks if t["status"] == "completed")
    overall_progress_pct = round((completed_tasks / total_tasks * 100)) if total_tasks > 0 else 0

    filled_blocks = int(overall_progress_pct / 10)
    empty_blocks = 10 - filled_blocks
    ascii_progress = f"{'█' * filled_blocks}{'░' * empty_blocks} {overall_progress_pct}%"

    pending_tasks = [t for t in all_tasks if t["status"] == "pending"]

    scored_tasks = []
    for t in pending_tasks:
        try:
            exam_dt = datetime.strptime(t["exam_date"], "%Y-%m-%dT%H:%M")
        except Exception:
            try:
                exam_dt = datetime.strptime(t["exam_date"], "%Y-%m-%d")
            except Exception:
                exam_dt = now + timedelta(days=30)

        delta_hours = max(1.0, (exam_dt - now).total_seconds() / 3600.0)
        days_left = max(0.1, delta_hours / 24.0)

        exam_urgency_score = round(100.0 / (days_left ** 0.8), 2)
        diff_weight = t["difficulty"] * 4.0

        deadline_bonus = 0
        if t["deadline"]:
            try:
                dl_dt = datetime.strptime(t["deadline"], "%Y-%m-%d")
                days_to_dl = (dl_dt - now).total_seconds() / 86400.0
                if days_to_dl <= 1:
                    deadline_bonus = 30
                elif days_to_dl <= 3:
                    deadline_bonus = 15
            except Exception:
                pass

        total_score = round(exam_urgency_score + diff_weight + deadline_bonus, 2)
        t["priority_score"] = total_score
        t["days_to_exam"] = round(days_left, 1)

        if total_score >= 25 or days_left <= 5:
            t["priority_category"] = "High Priority"
            t["priority_badge"] = "high"
        elif total_score >= 14:
            t["priority_category"] = "Medium Priority"
            t["priority_badge"] = "medium"
        else:
            t["priority_category"] = "Low Priority"
            t["priority_badge"] = "low"

        scored_tasks.append(t)

    scored_tasks.sort(key=lambda x: x["priority_score"], reverse=True)

    todays_plan = []
    accumulated_hours = 0.0
    for task in scored_tasks:
        if accumulated_hours < daily_budget:
            todays_plan.append(task)
            accumulated_hours += task["estimated_hours"]

    return jsonify({
        "overall_progress_pct": overall_progress_pct,
        "ascii_progress": ascii_progress,
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "pending_tasks_count": len(pending_tasks),
        "daily_budget_hours": daily_budget,
        "allocated_today_hours": round(accumulated_hours, 1),
        "todays_plan": todays_plan,
        "all_ranked_tasks": scored_tasks,
        "remaining_today_count": len(todays_plan)
    })


# --- PERFORMANCE REPORT ENGINE ---
@student_bp.route("/api/performance-report", methods=["GET"])
def performance_report():
    student_id = get_current_student_id()
    conn = database.get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT s.id, s.subject as name, s.difficulty, s.exam_date, s.color, s.total_units,
               COUNT(t.id) as total_tasks,
               SUM(CASE WHEN t.status = 'completed' THEN 1 ELSE 0 END) as completed_tasks,
               SUM(CASE WHEN t.status = 'pending' THEN 1 ELSE 0 END) as pending_tasks,
               SUM(t.estimated_hours) as total_hours
        FROM subjects s
        LEFT JOIN tasks t ON s.id = t.subject_id
        WHERE s.student_id = ?
        GROUP BY s.id;
    """, (student_id,))

    subject_rows = cursor.fetchall()
    conn.close()

    now = datetime.now()
    subject_stats = []
    total_all_tasks = 0
    total_all_completed = 0
    
    strongest_subject = None
    max_comp_rate = -1

    weakest_subject = None
    min_comp_rate = 999

    exam_countdowns = []

    for row in subject_rows:
        tot = row["total_tasks"] or 0
        comp = row["completed_tasks"] or 0
        pend = row["pending_tasks"] or 0
        rate = round((comp / tot * 100)) if tot > 0 else 0

        total_all_tasks += tot
        total_all_completed += comp

        subj_dict = {
            "id": row["id"],
            "name": row["name"],
            "difficulty": row["difficulty"],
            "exam_date": row["exam_date"],
            "color": row["color"],
            "total_tasks": tot,
            "completed_tasks": comp,
            "pending_tasks": pend,
            "completion_rate": rate
        }
        subject_stats.append(subj_dict)

        if tot > 0:
            if rate > max_comp_rate:
                max_comp_rate = rate
                strongest_subject = row["name"]
            if rate < min_comp_rate:
                min_comp_rate = rate
                weakest_subject = row["name"]

        try:
            exam_dt = datetime.strptime(row["exam_date"], "%Y-%m-%dT%H:%M")
        except Exception:
            try:
                exam_dt = datetime.strptime(row["exam_date"], "%Y-%m-%d")
            except Exception:
                exam_dt = now + timedelta(days=10)

        seconds_diff = (exam_dt - now).total_seconds()
        is_overdue = seconds_diff < 0
        abs_secs = abs(int(seconds_diff))
        days = abs_secs // 86400
        hours = (abs_secs % 86400) // 3600
        minutes = (abs_secs % 3600) // 60

        exam_countdowns.append({
            "subject_id": row["id"],
            "subject_name": row["name"],
            "color": row["color"],
            "exam_date": row["exam_date"],
            "days": days,
            "hours": hours,
            "minutes": minutes,
            "is_overdue": is_overdue,
            "seconds_total": seconds_diff
        })

    exam_countdowns.sort(key=lambda x: x["seconds_total"])
    overall_completion_rate = round((total_all_completed / total_all_tasks * 100)) if total_all_tasks > 0 else 0

    return jsonify({
        "total_tasks": total_all_tasks,
        "completed_tasks": total_all_completed,
        "pending_tasks": total_all_tasks - total_all_completed,
        "completion_rate": overall_completion_rate,
        "strongest_subject": strongest_subject or "N/A",
        "weakest_subject": weakest_subject or "N/A",
        "subjects_breakdown": subject_stats,
        "exam_countdowns": exam_countdowns
    })
