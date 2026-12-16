"""Well Tracker — thin Flask skin over core/ (rulebook: zero logic duplication)."""
import os
import secrets
from datetime import date

from flask import Flask, flash, redirect, render_template, request, session, url_for

from core import db, queries


class CrossEngineConnection:
    """Wrap a psycopg2 connection so core/ sees the sqlite3-style API.

    sqlite3 uses ? placeholders and executes directly on the connection;
    psycopg2 uses %s and needs a cursor. This adapter keeps queries.py
    engine-agnostic (schema parity rule, exit-clause.md).
    """

    def __init__(self, pg_conn):
        self._pg = pg_conn

    def execute(self, sql, params=()):
        cur = self._pg.cursor()
        cur.execute(sql.replace("?", "%s"), params)
        return cur  # psycopg2 cursors already provide .description/.fetchone/.fetchall

    def commit(self):
        self._pg.commit()

    def close(self):
        self._pg.close()


def get_engine_connection():
    """Return a connection speaking the sqlite3-style API regardless of engine."""
    conn = db.get_connection()
    if hasattr(conn, "cursor") and not hasattr(conn, "execute"):
        return CrossEngineConnection(conn)
    return conn


def _url_diagnostics() -> dict:
    """Non-secret info about DATABASE_URL as the runtime actually sees it."""
    url = os.environ.get("DATABASE_URL", "")
    diag = {"database_url_set": bool(url.strip()), "scheme": None,
            "host": None, "port": None}
    if url.strip():
        diag["scheme"] = url.split(":")[0]
        try:
            from core.db import _parse_postgres_url
            parsed = _parse_postgres_url(url)
            diag["host"], diag["port"] = parsed["host"], parsed["port"]
        except Exception:  # noqa: BLE001 — diagnostics must never crash the app
            diag["host"] = "PARSE_FAILED"
    return diag


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-only-insecure")

    # Boot softly: on serverless the DB may be unreachable (bad URL, IPv6-only
    # host, rotated password). Crash at import = opaque FUNCTION_INVOCATION_FAILED;
    # storing the error keeps the app alive so /healthz can tell us the truth.
    app.config["BOOT_ERROR"] = None
    try:
        conn = get_engine_connection()
        try:
            db.apply_migrations(conn)
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001 — deliberate: report, don't die
        app.config["BOOT_ERROR"] = f"{type(exc).__name__}: {exc}"

    @app.before_request
    def _db_guard():
        """While the DB is down, serve a readable 503 instead of crashing."""
        err = app.config.get("BOOT_ERROR")
        if not err:
            return None
        if request.endpoint == "healthz":
            return _health_payload(err)
        return f"Well Tracker cannot reach its database.\n{err}", 503

    def _health_payload(err):
        return {
            "status": "degraded",
            "error": err,
            "url": _url_diagnostics(),
        }

    @app.route("/")
    def dashboard():
        if not session.get("user"):
            return redirect(url_for("login"))
        conn = get_engine_connection()
        try:
            summary = queries.weekly_summary(conn)
            exercises = queries.list_exercises(conn)
        finally:
            conn.close()
        return render_template("dashboard.html", summary=summary, exercises=exercises)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = None
        if request.method == "POST":
            expected_user = os.getenv("APP_USERNAME", "")
            expected_pass = os.getenv("APP_PASSWORD", "")
            if (
                expected_user
                and secrets.compare_digest(request.form.get("username", ""), expected_user)
                and secrets.compare_digest(request.form.get("password", ""), expected_pass)
            ):
                session["user"] = expected_user
                return redirect(url_for("dashboard"))
            error = "Wrong username or password."
        return render_template("login.html", error=error)

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.route("/workout/new", methods=["GET", "POST"])
    def log_workout():
        if not session.get("user"):
            return redirect(url_for("login"))
        if request.method == "POST":
            conn = get_engine_connection()
            try:
                sid = queries.create_session(
                    conn,
                    session_date=request.form.get("date"),
                    gym_slot=request.form.get("slot"),
                    notes=request.form.get("notes", ""),
                    is_makeup=request.form.get("is_makeup") == "on",
                )
                for ex_id in request.form.getlist("exercise_ids"):
                    sets_field = request.form.get(f"sets_{ex_id}")
                    weight = request.form.get(f"weight_{ex_id}")
                    reps_field = request.form.get(f"reps_{ex_id}")
                    rir_field = request.form.get(f"rir_{ex_id}")
                    if not (sets_field and reps_field):
                        continue  # exercise not filled in this session — skip quietly
                    try:
                        num_sets = max(1, min(int(sets_field), 10))
                        weight_val = float(weight) if weight else None
                        rir_val = int(rir_field) if rir_field else None
                    except ValueError:
                        flash("Bad number for an exercise — row skipped.")
                        continue
                    for s in range(num_sets):
                        queries.log_set(
                            conn, sid, ex_id, s + 1, weight_val, int(reps_field), reps_in_reserve=rir_val
                        )
                flash("Session saved.")
                return redirect(url_for("session_detail", session_id=sid))
            except ValueError as exc:
                flash(str(exc))
            finally:
                conn.close()
        conn = get_engine_connection()
        try:
            exercises = queries.list_exercises(conn)
        finally:
            conn.close()
        return render_template("log_workout.html", exercises=exercises)

    @app.route("/session/<session_id>")
    def session_detail(session_id):
        if not session.get("user"):
            return redirect(url_for("login"))
        conn = get_engine_connection()
        try:
            detail = queries.get_session_detail(conn, session_id)
        finally:
            conn.close()
        if detail is None:
            flash("Session not found.")
            return redirect(url_for("dashboard"))
        return render_template("session_detail.html", detail=detail)

    @app.route("/meals", methods=["GET", "POST"])
    def log_meal():
        if not session.get("user"):
            return redirect(url_for("login"))
        today = date.today().isoformat()
        if request.method == "POST":
            conn = get_engine_connection()
            try:
                queries.add_meal(
                    conn,
                    meal_date=request.form.get("date") or today,
                    item_name=request.form.get("item_name", ""),
                    kcal=int(request.form.get("kcal") or 0),
                    protein_g=float(request.form.get("protein_g") or 0),
                    carbs_g=float(request.form.get("carbs_g") or 0),
                    fat_g=float(request.form.get("fat_g") or 0),
                    source_tier=request.form.get("source_tier", "MANUAL"),
                )
                flash("Meal logged.")
            except ValueError as exc:
                flash(str(exc))
            finally:
                conn.close()
            return redirect(url_for("log_meal", date=request.form.get("date") or today))
        conn = get_engine_connection()
        try:
            view_date = request.args.get("date") or today
            totals = queries.daily_totals(conn, view_date)
            meals = queries.meals_for_day(conn, view_date)
        finally:
            conn.close()
        return render_template("meals.html", view_date=view_date, totals=totals, meals=meals)

    @app.route("/healthz")
    def healthz():
        # Diagnostics probe: ok = DB reachable; degraded = carries boot error + URL info.
        if app.config.get("BOOT_ERROR"):
            return _health_payload(app.config["BOOT_ERROR"])
        return {"status": "ok"}

    # Serverless path shim: Vercel forwards only the REWRITTEN destination path
    # (/api/index) to this function — the browser's original URL never reaches
    # PATH_INFO. vercel.json therefore rewrites each route to /api/index?orig=<path>
    # and this shim reconstructs the real route from the orig parameter.
    _wsgi_original = app.wsgi_app

    def _strip_serverless_prefix(environ, start_response):
        from urllib.parse import parse_qs

        orig = parse_qs(environ.get("QUERY_STRING", "")).get("orig", [None])[0]
        if orig is not None:
            if orig.strip("/") in ("", "index", "api/index"):
                environ["PATH_INFO"] = "/"
            else:
                environ["PATH_INFO"] = "/" + orig.strip("/")
        else:
            # Fallback: direct function hits or LAN runs keep their PATH_INFO;
            # strip a literal /api/index prefix if present.
            path_info = environ.get("PATH_INFO", "")
            if path_info == "/api/index" or path_info.startswith("/api/index/"):
                environ["PATH_INFO"] = path_info[len("/api/index"):] or "/"
        return _wsgi_original(environ, start_response)

    app.wsgi_app = _strip_serverless_prefix

    return app
