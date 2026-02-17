from flask import Flask, render_template, request, redirect, session, send_file
import sqlite3
import pandas as pd
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = "aptitude_secret"

ADMIN_EMAIL = "adminteacher@gmail.com"
ADMIN_PASSWORD = "admin1234"


# ---------------- DATABASE ----------------
def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()

    conn.execute("""
    CREATE TABLE IF NOT EXISTS students (
        name TEXT,
        usn TEXT PRIMARY KEY
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS questions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question TEXT,
        option1 TEXT,
        option2 TEXT,
        option3 TEXT,
        option4 TEXT,
        answer TEXT
    )
    """)

    # marks stored as TEXT to allow BLOCKED
    conn.execute("""
    CREATE TABLE IF NOT EXISTS results (
        name TEXT,
        usn TEXT,
        marks TEXT
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS exam_status (
        id INTEGER PRIMARY KEY,
        status INTEGER
    )
    """)

    conn.execute("INSERT OR IGNORE INTO exam_status (id, status) VALUES (1, 0)")

    conn.commit()
    conn.close()


init_db()


# ---------------- HOME ----------------
@app.route("/")
def home():
    return render_template("home.html")


# ---------------- ADMIN LOGIN ----------------
@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        if request.form["email"] == ADMIN_EMAIL and request.form["password"] == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect("/admin-menu")
    return render_template("admin_login.html")


@app.route("/admin-menu")
def admin_menu():
    if "admin" not in session:
        return redirect("/admin-login")

    conn = get_db()
    status = conn.execute("SELECT status FROM exam_status WHERE id=1").fetchone()[0]
    conn.close()

    return render_template("admin_menu.html", status=status)


# ---------------- START / STOP EXAM ----------------
@app.route("/start-exam")
def start_exam():
    conn = get_db()
    conn.execute("UPDATE exam_status SET status=1 WHERE id=1")
    conn.commit()
    conn.close()
    return redirect("/admin-menu")


@app.route("/stop-exam")
def stop_exam():
    conn = get_db()
    conn.execute("UPDATE exam_status SET status=0 WHERE id=1")
    conn.commit()
    conn.close()
    return redirect("/admin-menu")


# ---------------- STUDENT LOGIN ----------------
@app.route("/student-login", methods=["GET", "POST"])
def student_login():
    conn = get_db()
    status = conn.execute("SELECT status FROM exam_status WHERE id=1").fetchone()[0]
    conn.close()

    if status == 0:
        return "Exam not started yet"

    if request.method == "POST":
        session["student_name"] = request.form["name"]
        session["student_usn"] = request.form["usn"]
        return redirect("/exam")

    return render_template("student_login.html")


# ---------------- EXAM PAGE ----------------
@app.route("/exam", methods=["GET", "POST"])
def exam():
    conn = get_db()
    status = conn.execute("SELECT status FROM exam_status WHERE id=1").fetchone()[0]
    conn.close()

    # Exam must be started by admin
    if status == 0:
        return "Exam not started yet"

    # When student submits login form
    if request.method == "POST":
        session["student_name"] = request.form["name"]
        session["student_usn"] = request.form["usn"]

    # Prevent direct access
    if "student_name" not in session:
        return redirect("/student-login")

    conn = get_db()
    questions = conn.execute("SELECT * FROM questions").fetchall()
    conn.close()

    return render_template("exam.html", questions=questions)
# ---------------- SUBMIT TEST ----------------
@app.route("/submit-test", methods=["POST"])
def submit_test():
    conn = get_db()
    questions = conn.execute("SELECT * FROM questions").fetchall()

    score = 0
    for q in questions:
        selected = request.form.get(f"q{q['id']}")
        if selected == q["answer"]:
            score += 1

    conn.execute(
        "INSERT INTO results (name, usn, marks) VALUES (?, ?, ?)",
        (session["student_name"], session["student_usn"], str(score))
    )

    conn.commit()
    conn.close()

    total = len(questions)
    return render_template("score.html", score=score, total=total)


# ---------------- BLOCK EXAM ----------------
@app.route("/block-exam", methods=["POST"])
def block_exam():
    conn = get_db()
    conn.execute(
        "INSERT INTO results (name, usn, marks) VALUES (?, ?, ?)",
        (session.get("student_name"), session.get("student_usn"), "BLOCKED")
    )
    conn.commit()
    conn.close()
    return "", 204


# ---------------- ADD QUESTIONS ----------------
@app.route("/add-questions", methods=["GET", "POST"])
def add_questions():
    conn = get_db()

    if request.method == "POST":
        conn.execute("""
            INSERT INTO questions (question, option1, option2, option3, option4, answer)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            request.form["question"],
            request.form["option1"],
            request.form["option2"],
            request.form["option3"],
            request.form["option4"],
            request.form["answer"]
        ))
        conn.commit()

    questions = conn.execute("SELECT * FROM questions").fetchall()
    next_qno = len(questions) + 1
    conn.close()

    return render_template("add_questions.html", questions=questions, next_qno=next_qno)


# ---------------- MANAGE STUDENTS ----------------
@app.route("/manage-students")
def manage_students():
    conn = get_db()
    students = conn.execute("SELECT * FROM students").fetchall()
    conn.close()
    return render_template("manage_students.html", students=students)


@app.route("/add-student", methods=["POST"])
def add_student():
    conn = get_db()
    conn.execute(
        "INSERT OR IGNORE INTO students VALUES (?, ?)",
        (request.form["name"], request.form["usn"])
    )
    conn.commit()
    conn.close()
    return redirect("/manage-students")


@app.route("/remove-student", methods=["POST"])
def remove_student():
    conn = get_db()
    conn.execute("DELETE FROM students WHERE usn=?", (request.form["usn"],))
    conn.commit()
    conn.close()
    return redirect("/manage-students")


# ---------------- VIEW RESULTS ----------------
@app.route("/view-results")
def view_results():
    conn = get_db()
    rows = conn.execute("SELECT * FROM results").fetchall()
    conn.close()
    return render_template("view_results.html", rows=rows)


# ---------------- DOWNLOAD EXCEL ----------------
@app.route("/download-excel")
def download_excel():
    conn = get_db()
    data = conn.execute("SELECT * FROM results").fetchall()
    conn.close()

    df = pd.DataFrame(data, columns=["Name", "USN", "Marks"])

    today = datetime.now().strftime("%d-%m-%Y")
    filename = f"attendance_report_{today}.xlsx"

    df.to_excel(filename, index=False)
    return send_file(filename, as_attachment=True)


# ---------------- RESET ----------------
@app.route("/reset-day")
def reset():
    conn = get_db()
    conn.execute("DELETE FROM results")
    conn.execute("DELETE FROM questions")
    conn.commit()
    conn.close()
    return redirect("/admin-menu")


# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)