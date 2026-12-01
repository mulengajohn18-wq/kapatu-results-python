
import os
import sqlite3
from functools import wraps
from html import escape

from flask import (
    Flask, request, redirect, url_for,
    session, flash, render_template_string
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

DB_PATH = os.environ.get("DATABASE_PATH", "kapatu_results.db")

CLASSES = [
    "Form 1", "Form 2", "Form 3", "Form 4",
    "Grade 11", "Grade 12"
]

SUBJECTS = [
    "Mathematics", "English", "ICT", "Civic Education",
    "Bemba", "RE", "Chemistry", "Physics", "Biology",
    "Commerce", "Principles of Accounts", "D&T",
    "Agricultural Science"
]

BASE = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kapatu Results Portal</title>
<style>
body{font-family:Arial;background:#f1f5f9;margin:0;color:#172033}
header{background:#12366b;color:white;text-align:center;padding:18px}
main{max-width:1000px;margin:auto;padding:15px}
.card{background:white;padding:18px;margin:12px 0;border-radius:9px}
input,select,button{padding:11px;margin:5px 0;border:1px solid #bbb;border-radius:5px;font-size:15px}
input,select{width:100%;box-sizing:border-box}
button{background:#12366b;color:white;border:0;cursor:pointer}
nav{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}
nav a{background:#12366b;color:white;padding:11px;text-decoration:none;border-radius:5px}
table{border-collapse:collapse;width:100%;background:white}
td,th{border:1px solid #ccc;padding:8px;text-align:left}
th{background:#e4ebf5}
table{margin-top:12px}
.checks{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px}
.checks label{background:#eef2f7;padding:8px}
.checks input{width:auto}
.message{background:#fff2cc;padding:10px;margin:10px 0}
.small{color:#64748b;font-size:13px}
@media print{header,nav,.no-print{display:none!important}body{background:white}}
</style>
</head>
<body>
<header>
<h2>KAPATU SECONDARY SCHOOL</h2>
<p>Ministry of Education</p>
<h3>STUDENT RESULTS MANAGEMENT PORTAL</h3>
</header>
<main>
{% with messages = get_flashed_messages() %}
{% for message in messages %}
<div class="message">{{ message }}</div>
{% endfor %}
{% endwith %}
{{ content|safe }}
</main>
</body>
</html>
"""


def db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialise():
    con = db()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS students(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        admission TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        class_name TEXT NOT NULL,
        gender TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS student_subjects(
        student_id INTEGER NOT NULL,
        subject TEXT NOT NULL,
        PRIMARY KEY(student_id, subject),
        FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS marks(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        subject TEXT NOT NULL,
        term TEXT NOT NULL,
        year INTEGER NOT NULL,
        score REAL NOT NULL,
        UNIQUE(student_id, subject, term, year),
        FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
    );
    """)

    admin = con.execute(
        "SELECT id FROM users WHERE username='admin'"
    ).fetchone()

    if not admin:
        con.execute(
            "INSERT INTO users(username,password,role) VALUES(?,?,?)",
            ("admin", generate_password_hash("Kapatu@2026"), "admin")
        )

    con.commit()
    con.close()


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            flash("Administrator access required.")
            return redirect(url_for("dashboard"))
        return function(*args, **kwargs)
    return wrapper


def page(content):
    return render_template_string(BASE, content=content)


@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        con = db()
        user = con.execute(
            "SELECT * FROM users WHERE username=?", (username,)
        ).fetchone()
        con.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))

        flash("Incorrect username or password.")

    content = """
    <div class="card">
    <h2>Administrator / Teacher Login</h2>
    <form method="post">
    <label>Username</label>
    <input name="username" required>
    <label>Password</label>
    <input name="password" type="password" required>
    <button type="submit">Login</button>
    </form>
    </div>
    """
    return page(content)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    con = db()
    student_count = con.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]
    mark_count = con.execute(
        "SELECT COUNT(*) FROM marks"
    ).fetchone()[0]
    teacher_count = con.execute(
        "SELECT COUNT(*) FROM users WHERE role='teacher'"
    ).fetchone()[0]
    con.close()

    content = f"""
    <div class="card">
    <h2>Welcome, {escape(session['username'])}</h2>
    <p>Account type: {escape(session['role'])}</p>
    <nav>
    <a href="/students">Students</a>
    <a href="/marks">Enter Marks</a>
    <a href="/reports">Reports</a>
    """

    if session["role"] == "admin":
        content += '<a href="/teachers">Manage Teachers</a>'

    content += """
    <a href="/change-password">Change Password</a>
    <a href="/logout">Logout</a>
    </nav>
    </div>
    """

    content += f"""
    <div class="card">
    <h3>Portal Summary</h3>
    <p>Total Students: <b>{student_count}</b></p>
    <p>Marks Records: <b>{mark_count}</b></p>
    <p>Teacher Accounts: <b>{teacher_count}</b></p>
    </div>
    """
    return page(content)


@app.route("/teachers", methods=["GET", "POST"])
@admin_required
def teachers():
    con = db()

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if len(username) < 3 or len(password) < 8:
            flash("Username must have at least 3 characters and password at least 8.")
        else:
            try:
                con.execute(
                    "INSERT INTO users(username,password,role) VALUES(?,?,?)",
                    (username, generate_password_hash(password), "teacher")
                )
                con.commit()
                flash("Teacher account created successfully.")
            except sqlite3.IntegrityError:
                flash("That username already exists.")

    rows = con.execute(
        "SELECT id,username FROM users WHERE role='teacher' ORDER BY username"
    ).fetchall()
    con.close()

    content = """
    <div class="card">
    <h2>Create Teacher Account</h2>
    <form method="post">
    <label>Teacher Username</label>
    <input name="username" required>
    <label>Temporary Password (minimum 8 characters)</label>
    <input name="password" type="password" required>
    <button>Create Teacher</button>
    </form>
    <p class="small">Give each teacher their own login details privately.</p>
    </div>
    <div class="card"><h2>Teacher Accounts</h2>
    <table><tr><th>Username</th></tr>
    """
    for row in rows:
        content += f"<tr><td>{escape(row['username'])}</td></tr>"
    content += "</table><p><a href='/dashboard'>Back to Dashboard</a></p></div>"
    return page(content)


@app.route("/students", methods=["GET", "POST"])
@login_required
def students():
    con = db()

    if request.method == "POST":
        admission = request.form.get("admission", "").strip()
        name = request.form.get("name", "").strip()
        class_name = request.form.get("class_name", "")
        gender = request.form.get("gender", "")
        selected = request.form.getlist("subjects")

        if not admission or not name or class_name not in CLASSES:
            flash("Please complete the student details.")
        elif not selected:
            flash("Select at least one subject.")
        elif any(s not in SUBJECTS for s in selected):
            flash("Invalid subject selection.")
        else:
            try:
                cur = con.execute(
                    """INSERT INTO students(admission,name,class_name,gender)
                    VALUES(?,?,?,?)""",
                    (admission, name, class_name, gender)
                )
                student_id = cur.lastrowid

                for subject in selected:
                    con.execute(
                        "INSERT INTO student_subjects(student_id,subject) VALUES(?,?)",
                        (student_id, subject)
                    )

                con.commit()
                flash("Student registered successfully.")
            except sqlite3.IntegrityError:
                flash("That admission number is already registered.")

    rows = con.execute("""
        SELECT s.*, GROUP_CONCAT(ss.subject, ', ') AS subjects
        FROM students s
        LEFT JOIN student_subjects ss ON s.id=ss.student_id
        GROUP BY s.id ORDER BY s.name
    """).fetchall()
    con.close()

    content = """
    <div class="card">
    <h2>Register Student</h2>
    <form method="post">
    <label>Admission Number</label>
    <input name="admission" required>
    <label>Student Full Name</label>
    <input name="name" required>
    <label>Class</label><select name="class_name">
    """
    for cls in CLASSES:
        content += f'<option>{escape(cls)}</option>'

    content += """
    </select>
    <label>Gender</label>
    <select name="gender"><option>Male</option><option>Female</option></select>
    <h3>Select Subjects</h3>
    <div class="checks">
    """
    for subject in SUBJECTS:
        content += f'<label><input type="checkbox" name="subjects" value="{escape(subject)}"> {escape(subject)}</label>'

    content += """
    </div>
    <button>Save Student</button>
    </form>
    </div>
    <div class="card"><h2>Registered Students</h2>
    <div style="overflow-x:auto"><table>
    <tr><th>Admission</th><th>Name</th><th>Class</th><th>Subjects</th></tr>
    """

    for row in rows:
        content += (
            f"<tr><td>{escape(row['admission'])}</td>"
            f"<td>{escape(row['name'])}</td>"
            f"<td>{escape(row['class_name'])}</td>"
            f"<td>{escape(row['subjects'] or '')}</td></tr>"
        )

    content += "</table></div><p><a href='/dashboard'>Back</a></p></div>"
    return page(content)


@app.route("/marks", methods=["GET", "POST"])
@login_required
def marks():
    con = db()

    if request.method == "POST":
        student_id = request.form.get("student_id")
        subject = request.form.get("subject")
        term = request.form.get("term")
        year = request.form.get("year")
        score_text = request.form.get("score", "")

        try:
            score = float(score_text)
            year_number = int(year)
            if not 0 <= score <= 100:
                raise ValueError()

            allowed = con.execute(
                "SELECT subject FROM student_subjects WHERE student_id=? AND subject=?",
                (student_id, subject)
            ).fetchone()

            if not allowed:
                flash("That subject is not allocated to this student.")
            else:
                con.execute("""
                    INSERT INTO marks(student_id,subject,term,year,score)
                    VALUES(?,?,?,?,?)
                    ON CONFLICT(student_id,subject,term,year)
                    DO UPDATE SET score=excluded.score
                """, (student_id, subject, term, year_number, score))
                con.commit()
                flash("Marks saved successfully.")
        except (ValueError, TypeError):
            flash("Enter a valid year and marks between 0 and 100.")

    student_rows = con.execute(
        "SELECT id,name,admission FROM students ORDER BY name"
    ).fetchall()

    records = con.execute("""
        SELECT m.*,s.name,s.admission
        FROM marks m JOIN students s ON s.id=m.student_id
        ORDER BY m.id DESC LIMIT 100
    """).fetchall()

    content = """
    <div class="card"><h2>Enter Student Marks</h2>
    <form method="post">
    <label>Student</label><select name="student_id" required>
    """
    for s in student_rows:
        content += (
            f'<option value="{s["id"]}">{escape(s["name"])} '
            f'({escape(s["admission"])})</option>'
        )

    content += """
    </select>
    <label>Subject</label><select name="subject">
    """
    for subject in SUBJECTS:
        content += f'<option>{escape(subject)}</option>'

    content += """
    </select>
    <label>Term</label><select name="term">
    <option>Term 1</option><option>Term 2</option><option>Term 3</option>
    </select>
    <label>Year</label><input name="year" type="number" value="2026" required>
    <label>Marks out of 100</label><input name="score" type="number" min="0" max="100" required>
    <button>Save Marks</button>
    </form></div>
    <div class="card"><h2>Recent Marks</h2>
    <div style="overflow-x:auto"><table>
    <tr><th>Student</th><th>Subject</th><th>Term</th><th>Year</th><th>Marks</th></tr>
    """

    for r in records:
        content += (
            f"<tr><td>{escape(r['name'])}</td>"
            f"<td>{escape(r['subject'])}</td>"
            f"<td>{escape(r['term'])}</td>"
            f"<td>{r['year']}</td><td>{r['score']}</td></tr>"
        )

    content += "</table></div><p><a href='/dashboard'>Back</a></p></div>"
    con.close()
    return page(content)


def grade(score):
    if score >= 75:
        return "Distinction"
    if score >= 60:
        return "Merit"
    if score >= 50:
        return "Credit"
    if score >= 40:
        return "Pass"
    return "Fail"


@app.route("/reports", methods=["GET", "POST"])
@login_required
def reports():
    con = db()
    students_list = con.execute(
        "SELECT id,name,admission,class_name FROM students ORDER BY name"
    ).fetchall()

    content = """
    <div class="card no-print">
    <h2>Generate Student Report</h2>
    <form method="post">
    <label>Student</label><select name="student_id" required>
    """
    for s in students_list:
        content += (
            f'<option value="{s["id"]}">{escape(s["name"])} '
            f'({escape(s["admission"])})</option>'
        )

    content += """
    </select>
    <label>Term</label><select name="term">
    <option>Term 1</option><option>Term 2</option><option>Term 3</option>
    </select>
    <label>Year</label><input name="year" type="number" value="2026">
    <button>Generate Report</button>
    </form></div>
    """

    if request.method == "POST":
        student_id = request.form.get("student_id")
        term = request.form.get("term")
        year = request.form.get("year")

        student = con.execute(
            "SELECT * FROM students WHERE id=?", (student_id,)
        ).fetchone()

        if student:
            records = con.execute("""
                SELECT subject,score FROM marks
                WHERE student_id=? AND term=? AND year=?
                ORDER BY subject
            """, (student_id, term, year)).fetchall()

            content += f"""
            <div class="card" id="report">
            <h2 style="text-align:center">KAPATU SECONDARY SCHOOL</h2>
            <h3 style="text-align:center">STUDENT ACADEMIC REPORT</h3>
            <p><b>Name:</b> {escape(student['name'])}</p>
            <p><b>Admission Number:</b> {escape(student['admission'])}</p>
            <p><b>Class:</b> {escape(student['class_name'])}</p>
            <p><b>Term:</b> {escape(term)} &nbsp; <b>Year:</b> {escape(year)}</p>
            <table><tr><th>Subject</th><th>Marks</th><th>Grade</th></tr>
            """

            total = 0
            for r in records:
                total += r["score"]
                content += (
                    f"<tr><td>{escape(r['subject'])}</td>"
                    f"<td>{r['score']}</td><td>{grade(r['score'])}</td></tr>"
                )

            content += "</table>"

            if records:
                average = total / len(records)
                content += (
                    f"<h3>Total: {total}</h3>"
                    f"<h3>Average: {average:.2f}%</h3>"
                    f"<h3>Overall Grade: {grade(average)}</h3>"
                )
            else:
                content += "<p>No marks found for this term and year.</p>"

            content += """
            <br><br>
            <p>Class Teacher: ________________________</p>
            <p>Head Teacher: _________________________</p>
            <p>School Stamp: _________________________</p>
            <button class="no-print" onclick="window.print()">Print / Save as PDF</button>
            </div>
            """

    con.close()
    content += '<p class="no-print"><a href="/dashboard">Back to Dashboard</a></p>'
    return page(content)


@app.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        old = request.form.get("old", "")
        new = request.form.get("new", "")
        confirm = request.form.get("confirm", "")

        con = db()
        user = con.execute(
            "SELECT * FROM users WHERE id=?", (session["user_id"],)
        ).fetchone()

        if not check_password_hash(user["password"], old):
            flash("Current password is incorrect.")
        elif len(new) < 8:
            flash("New password must contain at least 8 characters.")
        elif new != confirm:
            flash("New passwords do not match.")
        else:
            con.execute(
                "UPDATE users SET password=? WHERE id=?",
                (generate_password_hash(new), session["user_id"])
            )
            con.commit()
            flash("Password changed successfully.")

        con.close()

    content = """
    <div class="card"><h2>Change Password</h2>
    <form method="post">
    <label>Current Password</label><input name="old" type="password" required>
    <label>New Password</label><input name="new" type="password" required>
    <label>Confirm New Password</label><input name="confirm" type="password" required>
    <button>Change Password</button>
    </form><p><a href="/dashboard">Back</a></p></div>
    """
    return page(content)


initialise()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
