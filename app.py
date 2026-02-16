from flask import Flask, render_template, request, redirect, url_for, session, send_file
import sqlite3
import pandas as pd
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = "aptitude_secret"

ADMIN_EMAIL = "admin@gmail.com"
ADMIN_PASSWORD = "1234"


# ---------------- DATABASE ----------------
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
        qno INTEGER,
        question TEXT,
        option1 TEXT,
        option2 TEXT,
        option3 TEXT,
        option4 TEXT,
        answer TEXT
    )
    """)

    conn.commit()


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

    conn.execute("""
    CREATE TABLE IF NOT EXISTS results (
        name TEXT,
        usn TEXT,
        marks INTEGER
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
    return render_template("admin_menu.html")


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


# ---------------- ADD QUESTIONS ----------------
@app.route("/add-questions", methods=["GET", "POST"])
def add_questions():
    conn = get_db()

    next_qno = conn.execute(
        "SELECT IFNULL(MAX(id),0)+1 FROM questions"
    ).fetchone()[0]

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
    conn.close()

    return render_template(
        "add_questions.html",
        questions=questions,
        next_qno=next_qno
    )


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
@app.route("/exam")
def exam():
    conn = get_db()
    questions = conn.execute("SELECT * FROM questions").fetchall()
    conn.close()
    return render_template("exam.html", questions=questions)


# ---------------- SUBMIT EXAM ----------------
@app.route("/submit-exam", methods=["POST"])
def submit_exam():
    conn = get_db()
    questions = conn.execute("SELECT * FROM questions").fetchall()

    score = 0
    for q in questions:
        if request.form.get(f"q{q['id']}") == q["answer"]:
            score += 1

    conn.execute(
        "INSERT INTO results (name, usn, marks) VALUES (?, ?, ?)",
        (session["student_name"], session["student_usn"], score)
    )

    conn.commit()
    conn.close()

    return render_template("score.html", score=score)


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
    conn.execute("INSERT OR IGNORE INTO students VALUES (?, ?)",
                 (request.form["name"], request.form["usn"]))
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
    results = conn.execute("SELECT * FROM results").fetchall()
    conn.close()
    return render_template("view_results.html", results=results)


# ---------------- DOWNLOAD EXCEL ----------------
@app.route("/download-excel")
def download_excel():
    conn = get_db()
    data = conn.execute("SELECT * FROM results").fetchall()
    conn.close()

    df = pd.DataFrame(data, columns=["Name", "USN", "Marks"])

    today = datetime.now().strftime("%d-%m-%Y")
    filename = f"attendance_report_{today}.xlsx"

    with pd.ExcelWriter(filename, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, startrow=2)
        ws = writer.sheets["Sheet1"]
        ws["A1"] = "APTITUDE TEST REPORT"
        ws["A2"] = f"Date: {today}"

    return send_file(filename, as_attachment=True)


# ---------------- RESET ----------------
@app.route("/reset")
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