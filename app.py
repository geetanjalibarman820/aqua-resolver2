"""
Aqua Resolver — Campus Issue & Complaint Management System
Single-file Python Flask backend with SQLite auto-initialization.
"""

import os
import sqlite3
from datetime import datetime
from functools import wraps

from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "aqua-resolver-secret-key-2026")

VALID_CATEGORIES = ("Plumbing", "Electrical", "Cleaning", "Internet / Wi-Fi", "Other")
VALID_STATUSES = ("Pending", "In Progress", "Resolved")


def get_db():
    """Open a SQLite connection with dictionary-style row access."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Auto-create database.db tables and seed default users and sample complaints."""
    conn = get_db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('Student', 'Admin')),
            password_hash TEXT NOT NULL,
            UNIQUE(name, role)
        );

        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            assigned_worker TEXT NOT NULL DEFAULT 'Unassigned',
            created_at TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """
    )

    user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_count == 0:
        seed_users = [
            ("Aarav", "Student", generate_password_hash("student123")),
            ("Priya", "Student", generate_password_hash("student123")),
            ("Admin", "Admin", generate_password_hash("admin123")),
        ]
        conn.executemany(
            "INSERT INTO users (name, role, password_hash) VALUES (?, ?, ?)",
            seed_users,
        )

        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        seed_complaints = [
            (
                1,
                "Leaking Pipe in Washroom",
                "Plumbing",
                "Boys Hostel - Block A",
                "Water is leaking continuously from the sink pipe on the second floor.",
                "In Progress",
                "Ramesh Kumar",
                now,
            ),
            (
                2,
                "Slow Wi-Fi Connection",
                "Internet / Wi-Fi",
                "Library",
                "Wi-Fi disconnects frequently near the reading room desks.",
                "Pending",
                "Unassigned",
                now,
            ),
        ]
        conn.executemany(
            """
            INSERT INTO complaints
                (student_id, title, category, location, description, status, assigned_worker, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            seed_complaints,
        )

    conn.commit()
    conn.close()


init_db()


def role_required(required_role=None):
    """Protect page and API routes by session login and role."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user_id = session.get("user_id")
            role = session.get("role")
            if not user_id or not role:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Please sign in first."}), 401
                return redirect(url_for("login_page"))
            if required_role and role != required_role:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Access denied."}), 403
                return redirect(url_for("student_page" if role == "Student" else "admin_page"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


# ---------- Page Routes ----------

@app.route("/")
def index():
    """Redirect authenticated users to their dashboard, otherwise show login."""
    role = session.get("role")
    if role == "Student":
        return redirect(url_for("student_page"))
    if role == "Admin":
        return redirect(url_for("admin_page"))
    return redirect(url_for("login_page"))


@app.route("/login")
def login_page():
    """Render the login page."""
    return render_template("login.html")


@app.route("/student")
@role_required("Student")
def student_page():
    """Render the Student Dashboard."""
    return render_template("student.html", user_name=session.get("name"))


@app.route("/admin")
@role_required("Admin")
def admin_page():
    """Render the Admin Dashboard."""
    return render_template("admin.html", user_name=session.get("name"))


# ---------- Auth APIs ----------

@app.route("/api/login", methods=["POST"])
def api_login():
    """Authenticate user by role, name, and password."""
    data = request.get_json(silent=True) or {}
    role = (data.get("role") or "").strip()
    name = (data.get("name") or "").strip()
    password = data.get("password") or ""

    if role not in ("Student", "Admin") or not name or not password:
        return jsonify({"error": "Role, name, and password are required."}), 400

    conn = get_db()
    try:
        user = conn.execute(
            "SELECT * FROM users WHERE role = ? AND LOWER(name) = LOWER(?)",
            (role, name),
        ).fetchone()
    finally:
        conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid name or password."}), 401

    session.clear()
    session["user_id"] = user["id"]
    session["name"] = user["name"]
    session["role"] = user["role"]

    return jsonify({
        "message": "Login successful.",
        "redirect": "/student" if role == "Student" else "/admin",
    })


@app.route("/api/logout", methods=["POST"])
def api_logout():
    """Clear user session."""
    session.clear()
    return jsonify({"redirect": "/login"})


# ---------- Complaint APIs ----------

@app.route("/api/complaints", methods=["GET", "POST"])
@role_required()
def api_complaints():
    """GET complaints (own for Student, all for Admin) or POST a new Student complaint."""
    conn = get_db()
    try:
        if request.method == "GET":
            if session["role"] == "Admin":
                rows = conn.execute(
                    """
                    SELECT c.*, u.name AS student_name
                    FROM complaints c
                    JOIN users u ON c.student_id = u.id
                    ORDER BY c.id DESC
                    """
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, title, category, location, description, status, assigned_worker, created_at
                    FROM complaints
                    WHERE student_id = ?
                    ORDER BY id DESC
                    """,
                    (session["user_id"],),
                ).fetchall()
            return jsonify([dict(r) for r in rows])

        # POST: Create a new complaint (Student)
        if session["role"] != "Student":
            return jsonify({"error": "Only students can submit complaints."}), 403

        data = request.get_json(silent=True) or {}
        title = (data.get("title") or "").strip()
        category = (data.get("category") or "").strip()
        location = (data.get("location") or "").strip()
        description = (data.get("description") or "").strip()

        if not all([title, category, location, description]):
            return jsonify({"error": "Please fill in all fields."}), 400
        if category not in VALID_CATEGORIES:
            return jsonify({"error": "Please select a valid category."}), 400

        created_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        cursor = conn.execute(
            """
            INSERT INTO complaints (student_id, title, category, location, description, status, assigned_worker, created_at)
            VALUES (?, ?, ?, ?, ?, 'Pending', 'Unassigned', ?)
            """,
            (session["user_id"], title, category, location, description, created_at),
        )
        conn.commit()
        new_row = conn.execute(
            "SELECT id, title, category, location, description, status, assigned_worker, created_at FROM complaints WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()

        return jsonify({
            "message": "Your complaint has been submitted successfully.",
            "complaint": dict(new_row),
        }), 201
    finally:
        conn.close()


@app.route("/api/complaints/<int:complaint_id>", methods=["PUT"])
@role_required("Admin")
def api_update_complaint(complaint_id):
    """Update complaint status and assigned worker (Admin only)."""
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "").strip()
    assigned_worker = (data.get("assigned_worker") or "").strip() or "Unassigned"

    if status not in VALID_STATUSES:
        return jsonify({"error": "Invalid status selected."}), 400

    conn = get_db()
    try:
        existing = conn.execute("SELECT id FROM complaints WHERE id = ?", (complaint_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Complaint not found."}), 404

        conn.execute(
            "UPDATE complaints SET status = ?, assigned_worker = ? WHERE id = ?",
            (status, assigned_worker, complaint_id),
        )
        conn.commit()
        return jsonify({"message": "Complaint updated successfully."})
    finally:
        conn.close()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0" if os.environ.get("PORT") else "127.0.0.1", port=port, debug=not os.environ.get("PORT"))
