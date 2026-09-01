import sqlite3
import os
from werkzeug.security import generate_password_hash
from datetime import datetime, timedelta

DB_FILE = os.path.join(os.path.dirname(__file__), "study_planner.db")

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    # 1. Students table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        is_admin INTEGER DEFAULT 0,
        status TEXT DEFAULT 'active',
        target_daily_hours REAL DEFAULT 3.5,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Auto-add missing columns to existing database
    cursor.execute("PRAGMA table_info(students);")
    cols = [column[1] for column in cursor.fetchall()]
    if "is_admin" not in cols:
        cursor.execute("ALTER TABLE students ADD COLUMN is_admin INTEGER DEFAULT 0;")
    if "status" not in cols:
        cursor.execute("ALTER TABLE students ADD COLUMN status TEXT DEFAULT 'active';")

    # 2. Subjects table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        subject TEXT NOT NULL, -- Subject name
        total_units INTEGER DEFAULT 5,
        difficulty INTEGER DEFAULT 3,
        exam_date TEXT NOT NULL,
        color TEXT DEFAULT '#06b6d4',
        FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE
    );
    """)

    # Check and rename/add column 'subject' in subjects if needed
    cursor.execute("PRAGMA table_info(subjects);")
    subj_cols = [c[1] for c in cursor.fetchall()]
    if "name" in subj_cols and "subject" not in subj_cols:
        cursor.execute("ALTER TABLE subjects RENAME COLUMN name TO subject;")

    # 3. Tasks table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject_id INTEGER NOT NULL,
        task TEXT NOT NULL, -- Task description / title
        estimated_hours REAL DEFAULT 1.0,
        deadline TEXT,
        status TEXT DEFAULT 'pending',
        completed_at TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (subject_id) REFERENCES subjects (id) ON DELETE CASCADE
    );
    """)

    # Check and rename/add column 'task' in tasks if needed
    cursor.execute("PRAGMA table_info(tasks);")
    task_cols = [c[1] for c in cursor.fetchall()]
    if "title" in task_cols and "task" not in task_cols:
        cursor.execute("ALTER TABLE tasks RENAME COLUMN title TO task;")

    # 4. Study Sessions table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS study_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        subject TEXT NOT NULL,
        duration INTEGER NOT NULL, -- Duration in minutes
        date TEXT DEFAULT CURRENT_DATE,
        notes TEXT,
        FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE
    );
    """)

    # Ensure study_sessions has subject and duration columns
    cursor.execute("PRAGMA table_info(study_sessions);")
    session_cols = [c[1] for c in cursor.fetchall()]
    if "subject_id" in session_cols and "subject" not in session_cols:
        cursor.execute("DROP TABLE IF EXISTS study_sessions;")
        cursor.execute("""
        CREATE TABLE study_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            duration INTEGER NOT NULL,
            date TEXT DEFAULT CURRENT_DATE,
            notes TEXT,
            FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE
        );
        """)

    # 5. Subject Presets table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS subject_presets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        default_difficulty INTEGER DEFAULT 3,
        category TEXT DEFAULT 'General',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    conn.commit()
    conn.close()

def seed_sample_data_if_empty():
    conn = get_db()
    cursor = conn.cursor()

    # 1. Seed Admin User
    cursor.execute("SELECT id FROM students WHERE email = 'admin@studyplanner.com';")
    if not cursor.fetchone():
        admin_pass = generate_password_hash("admin123")
        cursor.execute("""
            INSERT INTO students (name, email, password_hash, is_admin, status, target_daily_hours)
            VALUES (?, ?, ?, 1, 'active', 4.0);
        """, ("Platform Admin", "admin@studyplanner.com", admin_pass))

    # 2. Seed Subject Presets
    cursor.execute("SELECT COUNT(*) FROM subject_presets;")
    if cursor.fetchone()[0] == 0:
        presets = [
            ("Java Programming", 4, "Computer Science"),
            ("Database Management Systems (DBMS)", 3, "Computer Science"),
            ("Python & Data Analytics", 2, "Computer Science"),
            ("Data Structures & Algorithms", 5, "Computer Science"),
            ("Operating Systems", 4, "Computer Science"),
            ("Computer Networks", 3, "Computer Science"),
            ("Software Engineering", 2, "Software Engineering"),
            ("Web Development", 2, "Web Tech")
        ]
        cursor.executemany("""
            INSERT INTO subject_presets (name, default_difficulty, category)
            VALUES (?, ?, ?);
        """, presets)

    # 3. Seed Demo Student
    cursor.execute("SELECT COUNT(*) FROM students WHERE is_admin = 0;")
    if cursor.fetchone()[0] == 0:
        demo_email = "student@example.com"
        demo_pass = generate_password_hash("password123")
        cursor.execute("""
            INSERT INTO students (name, email, password_hash, is_admin, status, target_daily_hours)
            VALUES (?, ?, ?, 0, 'active', 3.5);
        """, ("Alex Student", demo_email, demo_pass))
        student_id = cursor.lastrowid

        today = datetime.now()

        subjects_data = [
            ("Java", 6, 4, (today + timedelta(days=5, hours=12)).strftime("%Y-%m-%dT%H:%M"), "#ef4444"),
            ("DBMS", 5, 3, (today + timedelta(days=8, hours=9)).strftime("%Y-%m-%dT%H:%M"), "#f59e0b"),
            ("Python", 4, 2, (today + timedelta(days=12, hours=14)).strftime("%Y-%m-%dT%H:%M"), "#10b981"),
            ("Data Structures", 8, 5, (today + timedelta(days=15, hours=10)).strftime("%Y-%m-%dT%H:%M"), "#8b5cf6")
        ]

        subject_ids = {}
        for sub_name, units, diff, exam_dt, color in subjects_data:
            cursor.execute("""
                INSERT INTO subjects (student_id, subject, total_units, difficulty, exam_date, color)
                VALUES (?, ?, ?, ?, ?, ?);
            """, (student_id, sub_name, units, diff, exam_dt, color))
            subject_ids[sub_name] = cursor.lastrowid

        tasks_data = [
            (subject_ids["Java"], "Constructors + Inheritance", 1.5, (today + timedelta(days=1)).strftime("%Y-%m-%d"), "completed"),
            (subject_ids["Java"], "Abstract Classes & Interfaces", 2.0, (today + timedelta(days=2)).strftime("%Y-%m-%d"), "completed"),
            (subject_ids["Java"], "Exception Handling & Collections", 2.5, (today + timedelta(days=3)).strftime("%Y-%m-%d"), "pending"),
            (subject_ids["Java"], "Multithreading & JVM Internal Basics", 3.0, (today + timedelta(days=4)).strftime("%Y-%m-%d"), "pending"),

            (subject_ids["DBMS"], "Normalization (1NF, 2NF, 3NF, BCNF)", 1.0, (today + timedelta(days=1)).strftime("%Y-%m-%d"), "pending"),
            (subject_ids["DBMS"], "Relational Algebra & SQL Joins", 1.5, (today + timedelta(days=3)).strftime("%Y-%m-%d"), "completed"),
            (subject_ids["DBMS"], "ACID Properties & Transaction Management", 2.0, (today + timedelta(days=5)).strftime("%Y-%m-%d"), "pending"),
            (subject_ids["DBMS"], "Indexing & B+ Trees", 2.0, (today + timedelta(days=7)).strftime("%Y-%m-%d"), "pending"),

            (subject_ids["Python"], "Pandas DataFrames & Data Cleaning", 1.0, (today + timedelta(days=1)).strftime("%Y-%m-%d"), "pending"),
            (subject_ids["Python"], "NumPy Arrays & Vectorization", 1.5, (today + timedelta(days=4)).strftime("%Y-%m-%d"), "pending"),
            (subject_ids["Python"], "Matplotlib & Seaborn Visualization", 2.0, (today + timedelta(days=8)).strftime("%Y-%m-%d"), "completed"),
            (subject_ids["Python"], "Flask Web API Basics", 2.5, (today + timedelta(days=10)).strftime("%Y-%m-%d"), "pending"),

            (subject_ids["Data Structures"], "Binary Search Trees & AVL Trees", 2.0, (today + timedelta(days=2)).strftime("%Y-%m-%d"), "completed"),
            (subject_ids["Data Structures"], "Graph Traversals (BFS & DFS)", 2.5, (today + timedelta(days=6)).strftime("%Y-%m-%d"), "completed"),
            (subject_ids["Data Structures"], "Dynamic Programming Essentials", 3.0, (today + timedelta(days=11)).strftime("%Y-%m-%d"), "pending"),
            (subject_ids["Data Structures"], "Heap & Priority Queues", 2.0, (today + timedelta(days=13)).strftime("%Y-%m-%d"), "pending")
        ]

        for sub_id, task_title, hrs, deadline, status in tasks_data:
            comp_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if status == "completed" else None
            cursor.execute("""
                INSERT INTO tasks (subject_id, task, estimated_hours, deadline, status, completed_at)
                VALUES (?, ?, ?, ?, ?, ?);
            """, (sub_id, task_title, hrs, deadline, status, comp_at))

        # Sample Study Sessions
        cursor.execute("""
            INSERT INTO study_sessions (student_id, subject, duration, date, notes)
            VALUES (?, ?, ?, ?, ?);
        """, (student_id, "Java", 180, (today - timedelta(days=2)).strftime("%Y-%m-%d"), "Mastered OOP principles"))

        cursor.execute("""
            INSERT INTO study_sessions (student_id, subject, duration, date, notes)
            VALUES (?, ?, ?, ?, ?);
        """, (student_id, "DBMS", 120, (today - timedelta(days=1)).strftime("%Y-%m-%d"), "Normal Form exercises"))

        cursor.execute("""
            INSERT INTO study_sessions (student_id, subject, duration, date, notes)
            VALUES (?, ?, ?, ?, ?);
        """, (student_id, "Data Structures", 150, (today - timedelta(days=3)).strftime("%Y-%m-%d"), "Trees & Graphs"))

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    seed_sample_data_if_empty()
    print("Database synced successfully.")
