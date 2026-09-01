from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from werkzeug.security import check_password_hash
from datetime import datetime, timedelta
import functools
import database

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

def admin_required(f):
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session or session.get("is_admin") != 1:
            if request.is_json or request.path.startswith("/admin/api/"):
                return jsonify({"error": "Admin authentication required"}), 403
            return redirect(url_for("admin.admin_login_view"))
        return f(*args, **kwargs)
    return decorated_function


# --- ADMIN AUTH VIEWS & API ---
@admin_bp.route("/login", methods=["GET"])
def admin_login_view():
    if session.get("user_id") and session.get("is_admin") == 1:
        return redirect(url_for("admin.admin_dashboard"))
    return render_template("admin/login.html")

@admin_bp.route("/login", methods=["POST"])
def admin_login():
    data = request.json or request.form or {}
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, email, password_hash, is_admin, status FROM students WHERE email = ?", (email,))
    user = cursor.fetchone()
    conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid admin credentials"}), 401

    if user["is_admin"] != 1:
        return jsonify({"error": "Access denied. Admin credentials required."}), 403

    if user["status"] == "inactive":
        return jsonify({"error": "Admin account is deactivated."}), 403

    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    session["is_admin"] = 1

    return jsonify({"message": "Admin login successful", "redirect": "/admin"})

@admin_bp.route("/logout", methods=["POST", "GET"])
def admin_logout():
    session.clear()
    return redirect(url_for("admin.admin_login_view"))


# --- 1. ADMIN DASHBOARD ROUTE ---
@admin_bp.route("")
@admin_bp.route("/")
@admin_required
def admin_dashboard():
    conn = database.get_db()
    cursor = conn.cursor()

    # Total students (excluding admin)
    cursor.execute("SELECT COUNT(*) FROM students WHERE is_admin = 0;")
    total_students = cursor.fetchone()[0]

    # Total subjects
    cursor.execute("SELECT COUNT(*) FROM subjects;")
    total_subjects = cursor.fetchone()[0]

    # Total tasks & completed tasks
    cursor.execute("SELECT COUNT(*), SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) FROM tasks;")
    row_tasks = cursor.fetchone()
    total_tasks = row_tasks[0] or 0
    completed_tasks = row_tasks[1] or 0
    overall_completion_rate = round((completed_tasks / total_tasks * 100)) if total_tasks > 0 else 0

    # Total study sessions
    cursor.execute("SELECT COUNT(*) FROM study_sessions;")
    total_sessions = cursor.fetchone()[0]

    conn.close()

    return render_template("admin/dashboard.html",
                           total_students=total_students,
                           total_subjects=total_subjects,
                           total_tasks=total_tasks,
                           total_sessions=total_sessions,
                           overall_completion_rate=overall_completion_rate)


@admin_bp.route("/api/stats", methods=["GET"])
@admin_required
def admin_stats_api():
    conn = database.get_db()
    cursor = conn.cursor()

    # 1. Most Studied Subjects by Total Hours (converting duration in minutes to hours)
    cursor.execute("""
        SELECT subject, SUM(duration) / 60.0 as total_hours
        FROM study_sessions
        GROUP BY subject
        ORDER BY total_hours DESC
        LIMIT 6;
    """)
    most_studied_rows = cursor.fetchall()
    most_studied_labels = [r["subject"] for r in most_studied_rows] or ["Java", "DBMS", "Data Structures", "Python"]
    most_studied_data = [round(r["total_hours"], 1) for r in most_studied_rows] or [3.0, 2.0, 2.5, 1.5]

    # 2. Signups trend over last 30 days
    today = datetime.now().date()
    thirty_days_ago = today - timedelta(days=30)
    
    cursor.execute("""
        SELECT DATE(created_at) as signup_date, COUNT(*) as count
        FROM students
        WHERE is_admin = 0 AND DATE(created_at) >= ?
        GROUP BY DATE(created_at)
        ORDER BY signup_date ASC;
    """, (thirty_days_ago.strftime("%Y-%m-%d"),))
    signup_rows = cursor.fetchall()

    signups_by_date = {r["signup_date"]: r["count"] for r in signup_rows}
    
    signup_labels = []
    signup_data = []
    for i in range(30, -1, -1):
        dt_str = (today - timedelta(days=i)).strftime("%Y-%m-%d")
        signup_labels.append((today - timedelta(days=i)).strftime("%b %d"))
        signup_data.append(signups_by_date.get(dt_str, 0))

    conn.close()

    return jsonify({
        "most_studied": {
            "labels": most_studied_labels,
            "data": most_studied_data
        },
        "signup_trend": {
            "labels": signup_labels,
            "data": signup_data
        }
    })


# --- 2. STUDENT LIST & INSPECTION (/admin/students) ---
@admin_bp.route("/students", methods=["GET"])
@admin_required
def admin_students_page():
    search = request.args.get("search", "").strip()
    page = int(request.args.get("page", 1))
    per_page = 10
    offset = (page - 1) * per_page

    conn = database.get_db()
    cursor = conn.cursor()

    query_count = "SELECT COUNT(*) FROM students WHERE is_admin = 0"
    query = """
        SELECT st.id, st.name, st.email, st.status, st.created_at,
               COUNT(DISTINCT sb.id) as subject_count,
               COUNT(t.id) as total_tasks,
               SUM(CASE WHEN t.status = 'completed' THEN 1 ELSE 0 END) as completed_tasks
        FROM students st
        LEFT JOIN subjects sb ON st.id = sb.student_id
        LEFT JOIN tasks t ON sb.id = t.subject_id
        WHERE st.is_admin = 0
    """
    params = []

    if search:
        query_count += " AND (name LIKE ? OR email LIKE ?)"
        query += " AND (st.name LIKE ? OR st.email LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])

    query += " GROUP BY st.id ORDER BY st.id DESC LIMIT ? OFFSET ?"

    cursor.execute(query_count, params if search else ())
    total_records = cursor.fetchone()[0]

    params.extend([per_page, offset])
    cursor.execute(query, params)
    students_rows = cursor.fetchall()
    conn.close()

    students_list = []
    for r in students_rows:
        tot = r["total_tasks"] or 0
        comp = r["completed_tasks"] or 0
        pct = round((comp / tot * 100)) if tot > 0 else 0
        students_list.append({
            "id": r["id"],
            "name": r["name"],
            "email": r["email"],
            "status": r["status"],
            "created_at": r["created_at"],
            "subject_count": r["subject_count"],
            "completion_rate": pct
        })

    total_pages = max(1, (total_records + per_page - 1) // per_page)

    return render_template("admin/students.html",
                           students=students_list,
                           search=search,
                           page=page,
                           total_pages=total_pages,
                           total_records=total_records)


@admin_bp.route("/students/<int:student_id>", methods=["GET"])
@admin_required
def admin_student_detail(student_id):
    conn = database.get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT id, name, email, status, created_at, target_daily_hours FROM students WHERE id = ?", (student_id,))
    student = cursor.fetchone()

    if not student:
        conn.close()
        return jsonify({"error": "Student not found"}), 404

    # Enrolled subjects with tasks
    cursor.execute("SELECT * FROM subjects WHERE student_id = ? ORDER BY exam_date ASC", (student_id,))
    subjects = [dict(s) for s in cursor.fetchall()]

    for s in subjects:
        cursor.execute("SELECT * FROM tasks WHERE subject_id = ? ORDER BY deadline ASC", (s["id"],))
        s["tasks"] = [dict(t) for t in cursor.fetchall()]

    conn.close()

    if request.is_json or request.args.get("format") == "json":
        return jsonify({"student": dict(student), "subjects": subjects})

    return render_template("admin/student_detail.html", student=student, subjects=subjects)


@admin_bp.route("/students/<int:student_id>/toggle-status", methods=["POST"])
@admin_required
def toggle_student_status(student_id):
    conn = database.get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT status, is_admin FROM students WHERE id = ?", (student_id,))
    student = cursor.fetchone()

    if not student:
        conn.close()
        return jsonify({"error": "Student not found"}), 404

    if student["is_admin"] == 1:
        conn.close()
        return jsonify({"error": "Cannot deactivate admin account"}), 400

    new_status = "inactive" if student["status"] == "active" else "active"
    cursor.execute("UPDATE students SET status = ? WHERE id = ?", (new_status, student_id))
    conn.commit()
    conn.close()

    return jsonify({"message": f"Student status updated to {new_status}", "new_status": new_status})


# --- 3. SUBJECT PRESETS CRUD (/admin/subjects or /admin/presets) ---
@admin_bp.route("/subjects", methods=["GET"])
@admin_bp.route("/presets", methods=["GET"])
@admin_required
def admin_presets_page():
    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM subject_presets ORDER BY id DESC;")
    presets = [dict(r) for r in cursor.fetchall()]
    conn.close()

    if request.is_json or request.args.get("format") == "json":
        return jsonify(presets)

    return render_template("admin/presets.html", presets=presets)


@admin_bp.route("/presets", methods=["POST"])
@admin_required
def add_preset():
    data = request.json or request.form or {}
    name = data.get("name", "").strip()
    difficulty = int(data.get("default_difficulty", 3))
    category = data.get("category", "General").strip() or "General"

    if not name:
        return jsonify({"error": "Subject name is required"}), 400

    conn = database.get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO subject_presets (name, default_difficulty, category)
            VALUES (?, ?, ?);
        """, (name, difficulty, category))
        conn.commit()
        preset_id = cursor.lastrowid
        conn.close()
        return jsonify({"message": "Subject preset created", "id": preset_id}), 201
    except Exception as e:
        conn.close()
        return jsonify({"error": "Preset with this name already exists"}), 400


@admin_bp.route("/presets/<int:preset_id>", methods=["DELETE"])
@admin_required
def delete_preset(preset_id):
    conn = database.get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM subject_presets WHERE id = ?", (preset_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Subject preset deleted"})
