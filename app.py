import csv, io, os, secrets, sqlite3, time
from datetime import date, datetime, timedelta, timezone
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from calc import stats

IST = timezone(timedelta(hours=5, minutes=30))  # change if you live outside India
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def now():
    return datetime.now(IST).date()


def secret_for(db_path):
    """Keep one key on disk so forms still work after a restart."""
    path = db_path + ".key"
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(16))
    with open(path) as f:
        return f.read()

BASE = os.path.dirname(os.path.abspath(__file__))


def migrate(con):
    """Upgrade a database made before logins, keeping its records."""
    cols = [r[1] for r in con.execute("PRAGMA table_info(subjects)")]
    if cols and "user_id" not in cols:
        con.executescript("""
        BEGIN;
        CREATE TABLE subjects_new (id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT NOT NULL COLLATE NOCASE,
          target INTEGER NOT NULL DEFAULT 75 CHECK (target BETWEEN 1 AND 100), UNIQUE (user_id, name));
        INSERT INTO subjects_new (id, name, target) SELECT id, name, target FROM subjects;
        DROP TABLE subjects;
        ALTER TABLE subjects_new RENAME TO subjects;
        COMMIT;""")


def add_lecture_counts(con):
    if "lectures" not in [r[1] for r in con.execute("PRAGMA table_info(slots)")]:
        con.execute("ALTER TABLE slots ADD COLUMN lectures INTEGER NOT NULL DEFAULT 1")


def create_app(db_path=os.path.join(BASE, "attendance.db")):
    app = Flask(__name__)
    app.secret_key = secret_for(db_path)

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(db_path)
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    @app.teardown_appcontext
    def close(_):
        if "db" in g:
            g.db.close()

    with sqlite3.connect(db_path) as con, open(os.path.join(BASE, "schema.sql")) as f:
        migrate(con)
        con.executescript(f.read())
        add_lecture_counts(con)

    @app.before_request
    def csrf():
        session.setdefault("token", secrets.token_hex(16))
        if request.method == "POST" and request.form.get("token") != session["token"]:
            abort(400, "This page expired. Go back, refresh and try again.")
        public = ("login", "signup", "static", "service_worker")
        if request.endpoint not in public and not session.get("uid"):
            return redirect(url_for("login"))

    fails = {}

    def sign_in(uid):
        session.clear()
        session.permanent = True
        session["uid"] = uid

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        if request.method == "POST":
            name = request.form.get("username", "").strip().lower()
            pw = request.form.get("password", "")
            if not 3 <= len(name) <= 30 or not 8 <= len(pw) <= 128:
                flash("Use a username of 3 to 30 characters and a password of at least 8.")
            else:
                try:
                    with db() as con:
                        uid = con.execute("INSERT INTO users (username, password) VALUES (?, ?)",
                                          (name, generate_password_hash(pw))).lastrowid
                        con.execute("UPDATE subjects SET user_id=? WHERE user_id IS NULL", (uid,))
                    sign_in(uid)
                    return redirect(url_for("dashboard"))
                except sqlite3.IntegrityError:
                    flash("That username is taken.")
        return render_template("auth.html", title="Sign up")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            name = request.form.get("username", "").strip().lower()
            count, since = fails.get(name, (0, 0))
            if time.time() - since > 300:
                count = 0
            user = db().execute("SELECT * FROM users WHERE username=?", (name,)).fetchone()
            if count >= 5:
                flash("Too many attempts. Try again in 5 minutes.")
            elif user and check_password_hash(user["password"], request.form.get("password", "")):
                fails.pop(name, None)
                sign_in(user["id"])
                return redirect(url_for("dashboard"))
            else:
                fails[name] = (count + 1, time.time())
                flash("Wrong username or password.")
        return render_template("auth.html", title="Log in")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    def subject_or_404(sid):
        row = db().execute("SELECT * FROM subjects WHERE id=? AND user_id=?", (sid, session["uid"])).fetchone()
        return row or abort(404)

    def save_subject(sid=None):
        name = " ".join(request.form.get("name", "").split())
        try:
            target = int(request.form.get("target", ""))
        except ValueError:
            target = 0
        if not 1 <= len(name) <= 60 or not 1 <= target <= 100:
            flash("Enter a name (up to 60 characters) and a target from 1 to 100.")
            return False
        try:
            with db() as con:
                if sid:
                    con.execute("UPDATE subjects SET name=?, target=? WHERE id=?", (name, target, sid))
                else:
                    con.execute("INSERT INTO subjects (name, target, user_id) VALUES (?, ?, ?)",
                                (name, target, session["uid"]))
        except sqlite3.IntegrityError:
            flash("You already have a subject with that name.")
            return False
        return True

    @app.get("/")
    def dashboard():
        rows = db().execute(
            "SELECT s.*, COUNT(r.id) total, COALESCE(SUM(r.present), 0) attended "
            "FROM subjects s LEFT JOIN records r ON r.subject_id = s.id "
            "WHERE s.user_id=? GROUP BY s.id ORDER BY s.name", (session["uid"],)).fetchall()
        subjects = [dict(r, **stats(r["attended"], r["total"], r["target"])) for r in rows]
        total = sum(s["total"] for s in subjects)
        attended = sum(s["attended"] for s in subjects)
        summary = stats(attended, total, 75)
        overall = summary["percent"]
        counts = dict(db().execute("SELECT subject_id, lectures FROM slots WHERE weekday=?", (now().weekday(),)).fetchall())
        today = []
        for sub in subjects:
            sub["today"] = counts.get(sub["id"], 0)
            if sub["today"]:
                marks = [r[0] for r in db().execute(
                    "SELECT present FROM records WHERE subject_id=? AND day=? ORDER BY id",
                    (sub["id"], now().isoformat()))]
                today.append(dict(sub, marks=marks))
        return render_template("dashboard.html", subjects=subjects, total=total, today=today,
                               low=[s for s in subjects if not s["ok"]],
                               attended=attended, overall=overall, summary=summary)

    @app.post("/subjects")
    def add():
        save_subject()
        return redirect(url_for("dashboard"))

    @app.route("/subjects/<int:sid>", methods=["GET", "POST"])
    def subject(sid):
        row = subject_or_404(sid)
        if request.method == "POST":
            save_subject(sid)
            return redirect(url_for("subject", sid=sid))
        records = db().execute("SELECT * FROM records WHERE subject_id=? ORDER BY day DESC, id DESC", (sid,)).fetchall()
        attended = sum(r["present"] for r in records)
        seen, points = 0, []
        for n, r in enumerate(reversed(records), 1):
            seen += r["present"]
            points.append(seen * 100 / n)
        line = " ".join(f"{i * 300 / max(len(points) - 1, 1):.1f},{100 - p:.1f}" for i, p in enumerate(points))
        yes = min(max(request.args.get("attend", 0, type=int), 0), 500)
        no = min(max(request.args.get("miss", 0, type=int), 0), 500)
        what = stats(attended + yes, len(records) + yes + no, row["target"]) if yes or no else None
        days = dict(db().execute("SELECT weekday, lectures FROM slots WHERE subject_id=?", (sid,)).fetchall())
        return render_template("subject.html", s=row, line=line, count=len(points), what=what,
                               yes=yes, no=no, days=days, names=DAYS, records=records, attended=attended,
                               st=stats(attended, len(records), row["target"]), today=now().isoformat())

    @app.post("/subjects/<int:sid>/delete")
    def delete(sid):
        subject_or_404(sid)
        with db() as con:
            con.execute("DELETE FROM subjects WHERE id=?", (sid,))
        return redirect(url_for("dashboard"))

    @app.post("/subjects/<int:sid>/mark")
    def mark(sid):
        subject_or_404(sid)
        status = request.form.get("status")
        try:
            day = date.fromisoformat(request.form.get("day") or now().isoformat())
        except ValueError:
            day = None
        if status not in ("present", "absent") or day is None or day > now():
            flash("Choose present or absent and a date that isn't in the future.")
        elif request.form.get("lecture", type=int) is not None and db().execute(
                "SELECT COUNT(*) FROM records WHERE subject_id=? AND day=?",
                (sid, day.isoformat())).fetchone()[0] >= request.form.get("lecture", type=int):
            flash("That lecture is already marked.")
        else:
            with db() as con:
                con.execute("INSERT INTO records (subject_id, day, present) VALUES (?, ?, ?)",
                            (sid, day.isoformat(), int(status == "present")))
            flash(f"Marked {status}.")
        back = url_for("subject", sid=sid) if request.form.get("back") == "subject" else url_for("dashboard")
        return redirect(back)

    @app.post("/records/<int:rid>/delete")
    def delete_record(rid):
        row = db().execute("SELECT r.subject_id FROM records r JOIN subjects s ON s.id=r.subject_id "
                           "WHERE r.id=? AND s.user_id=?", (rid, session["uid"])).fetchone() or abort(404)
        with db() as con:
            con.execute("DELETE FROM records WHERE id=?", (rid,))
        return redirect(url_for("subject", sid=row["subject_id"]))

    @app.post("/subjects/<int:sid>/timetable")
    def timetable(sid):
        subject_or_404(sid)
        rows = [(sid, d, min(n, 8)) for d in range(7)
                if (n := request.form.get(f"d{d}", 0, type=int)) > 0]
        with db() as con:
            con.execute("DELETE FROM slots WHERE subject_id=?", (sid,))
            con.executemany("INSERT INTO slots (subject_id, weekday, lectures) VALUES (?, ?, ?)", rows)
        flash("Timetable saved.")
        return redirect(url_for("subject", sid=sid))

    @app.get("/export.csv")
    def export():
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["Subject", "Date", "Status"])
        for name, day, present in db().execute(
                "SELECT s.name, r.day, r.present FROM records r JOIN subjects s "
                "ON s.id = r.subject_id WHERE s.user_id=? ORDER BY r.day, r.id", (session["uid"],)):
            if name.startswith(("=", "+", "-", "@")):
                name = "'" + name  # stop spreadsheets running it as a formula
            w.writerow([name, day, "Present" if present else "Absent"])
        return out.getvalue(), {"Content-Type": "text/csv; charset=utf-8",
                                "Content-Disposition": "attachment; filename=attendance.csv"}

    @app.get("/sw.js")
    def service_worker():
        return app.send_static_file("sw.js")

    return app


if __name__ == "__main__":
    create_app().run(host=os.environ.get("HOST", "127.0.0.1"), debug=False)
