from flask import Flask, render_template, request, redirect, session
import sqlite3
from flask import flash

app = Flask(__name__)
app.secret_key = "secret123"

app.config["SESSION_PERMANENT"] = False
app.config["SESSION_USE_SIGNER"] = True
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# ---------------- DATABASE ----------------

def get_db():
    return sqlite3.connect("database.db")


def create_tables():

    conn = get_db()
    cursor = conn.cursor()

    # Updates table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS updates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        time_slot TEXT,
        task TEXT,
        completed TEXT,
        ongoing TEXT,
        challenges TEXT,
        date TEXT
    )
    """)

    # Admin table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS admin (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE,
        password TEXT
    )
    """)

    # Insert default admin if not exists
    cursor.execute("""
    INSERT INTO admin (name, password)
    SELECT 'Admin', '1234'
    WHERE NOT EXISTS (SELECT 1 FROM admin)
    """)

    conn.commit()
    conn.close()

create_tables()

# ---------------- LOGIN ----------------

@app.route("/", methods=["GET", "POST"])
def login():

    error = ""

    if request.method == "POST":

        role = request.form["role"]
        name = request.form.get("name", "")

        # ADMIN LOGIN
        if role == "admin":

            password = request.form["password"]

            conn = get_db()
            cursor = conn.cursor()

            cursor.execute(
                "SELECT * FROM admin WHERE name=? AND password=?",
                (name, password)
            )

            admin = cursor.fetchone()
            conn.close()

            if admin:

                session["admin"] = True
                session["admin_name"] = name

                return redirect("/admin")

            else:
                error = "❌ Wrong Password"


        # MEMBER LOGIN
        else:

            session["name"] = name
            return redirect("/member")

    return render_template("login.html", error=error)

# ---------------- MEMBER PAGE ----------------

@app.route("/member", methods=["GET", "POST"])
def member():

    if "name" not in session:
        return redirect("/")

    name = session["name"]

    success = ""

    if request.method == "POST":

        date = request.form["date"]

        start_times = request.form.getlist("start_time[]")
        end_times = request.form.getlist("end_time[]")
        tasks = request.form.getlist("task[]")

        completed = request.form["completed"]
        ongoing = request.form["ongoing"]
        challenges = request.form["challenges"]

        time_slots = []
        task_list = []

        for i in range(len(tasks)):
            slot = start_times[i] + " - " + end_times[i]

            time_slots.append(slot)
            task_list.append(tasks[i])

        time_slot_str = ", ".join(time_slots)
        task_str = ", ".join(task_list)

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()

        cursor.execute("""
        INSERT INTO updates
        (name,time_slot,task,completed,ongoing,challenges,date)
        VALUES (?,?,?,?,?,?,?)
        """, (
            session["name"],
            time_slot_str,
            task_str,
            completed,
            ongoing,
            challenges,
            date
        ))

        conn.commit()
        conn.close()

        flash("Update submitted successfully!")

        return redirect("/member")

    return render_template(
        "member.html",
        name=name,
        success=success
    )


# ---------------- ADMIN PAGE ----------------

@app.route("/admin")
def admin_dashboard():

    if not session.get("admin"):
        return redirect("/")

    admin_name = session.get("admin_name")   # Get admin name

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("""
    SELECT * FROM updates
    ORDER BY date DESC, id DESC
    """)

    rows = cursor.fetchall()

    formatted_data = []

    for row in rows:

        time_slot = row[2].replace(",", "<br>")
        task = row[3].replace(",", "<br>")

        formatted_row = list(row)

        formatted_row[2] = time_slot
        formatted_row[3] = task

        formatted_data.append(formatted_row)

    conn.close()

    return render_template(
        "admin.html",
        data=formatted_data,
        admin_name=admin_name     # Send name to HTML
    )
@app.route("/change_password", methods=["GET", "POST"])
def change_password():

    if not session.get("admin"):
        return redirect("/")

    error = ""
    success = ""

    if request.method == "POST":

        old = request.form["old_password"]
        new = request.form["new_password"]
        confirm = request.form["confirm_password"]

        conn = get_db()
        cursor = conn.cursor()

        # Check old password
        cursor.execute(
            "SELECT * FROM admin WHERE password=?",
            (old,)
        )

        admin = cursor.fetchone()

        if not admin:
            error = "❌ Old password is wrong"

        elif new != confirm:
            error = "❌ Passwords do not match"

        else:
            # Update password
            cursor.execute(
                "UPDATE admin SET password=? WHERE name=?",
                (new, session["admin_name"])
            )

            conn.commit()
            conn.close()

            flash("✅ Password changed. Please login again.")

            return redirect("/logout")

        conn.close()

    return render_template(
        "change_password.html",
        error=error,
        success=success
    )


@app.route("/delete/<int:entry_id>")
def delete(entry_id):

    if not session.get("admin"):
        return redirect("/")

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute("DELETE FROM updates WHERE id=?", (entry_id,))

    conn.commit()
    conn.close()

    return redirect("/admin")

@app.after_request
def no_cache(response):

    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    return response

# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():

    session.clear()
    session.modified = True

    return redirect("/")


if __name__ == "__main__":
    app.run(debug=True)
