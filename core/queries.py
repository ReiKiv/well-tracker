"""CRUD helpers for workouts, meals, and weekly summaries.

All functions take a live DB connection (from core.db.get_connection) and
return plain dicts/lists — no ORM, keeping the layer portable across
SQLite and Postgres. Cross-engine note: psycopg2 placeholders are %s while
SQLite uses ?. The adapter in app/__init__.py normalizes binding style.
"""
import uuid
from datetime import date, timedelta

VALID_SLOTS = ("GYM_A", "GYM_B", "GYM_C", "SAT")

_EX_COLS = "id, name, gym_slot, target_sets, target_reps_low, target_reps_high, rest_seconds, notes"


def new_id() -> str:
    """Generate a fresh primary key (uuid4, stored as TEXT)."""
    return str(uuid.uuid4())


# ---------- Workouts ----------

def list_exercises(conn, gym_slot=None):
    """Return exercise catalog, optionally filtered by gym slot."""
    if gym_slot and gym_slot not in VALID_SLOTS:
        raise ValueError(f"gym_slot must be one of {VALID_SLOTS}, got {gym_slot!r}")
    cols = [d[0] for d in conn.execute(f"SELECT {_EX_COLS} FROM exercises LIMIT 0").description]
    if gym_slot:
        rows = conn.execute(
            f"SELECT {_EX_COLS} FROM exercises WHERE gym_slot = ? ORDER BY name", (gym_slot,)
        ).fetchall()
    else:
        rows = conn.execute(
            f"SELECT {_EX_COLS} FROM exercises ORDER BY gym_slot, name"
        ).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def create_session(conn, session_date, gym_slot, notes="", is_makeup=False):
    """Insert a workout session; returns its new id."""
    if gym_slot not in VALID_SLOTS:
        raise ValueError(f"gym_slot must be one of {VALID_SLOTS}, got {gym_slot!r}")
    _validate_iso_date(session_date)
    sid = new_id()
    conn.execute(
        "INSERT INTO sessions (id, session_date, gym_slot, is_makeup, notes) VALUES (?, ?, ?, ?, ?)",
        (sid, session_date, gym_slot, int(is_makeup), notes),
    )
    conn.commit()
    return sid


def log_set(conn, session_id, exercise_id, set_number, weight_kg, reps, reps_in_reserve=None, rest_seconds=90, notes=""):
    """Log one working set. weight_kg may be None for bodyweight lifts."""
    if set_number < 1:
        raise ValueError("set_number must be >= 1")
    if reps < 0:
        raise ValueError("reps must be >= 0")
    lid = new_id()
    conn.execute(
        "INSERT INTO set_logs (id, session_id, exercise_id, set_number, weight_kg, reps, reps_in_reserve, rest_seconds, notes) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (lid, session_id, exercise_id, set_number, weight_kg, reps, reps_in_reserve, rest_seconds, notes),
    )
    conn.commit()
    return lid


def get_session_detail(conn, session_id):
    """Return a session with all its set logs, grouped for display."""
    row = conn.execute(
        "SELECT id, session_date, gym_slot, is_makeup, notes FROM sessions WHERE id = ?",
        (session_id,),
    ).fetchone()
    if row is None:
        return None
    detail = {
        "id": row[0], "session_date": row[1], "gym_slot": row[2],
        "is_makeup": bool(row[3]), "notes": row[4], "sets": [],
    }
    cols = [d[0] for d in conn.execute(
        "SELECT sl.id, sl.exercise_id, e.name, sl.set_number, sl.weight_kg, sl.reps, "
        "sl.reps_in_reserve, sl.rest_seconds, sl.notes FROM set_logs sl JOIN exercises e "
        "ON e.id = sl.exercise_id LIMIT 0").description]
    for r in conn.execute(
        "SELECT sl.id, sl.exercise_id, e.name, sl.set_number, sl.weight_kg, sl.reps, "
        "sl.reps_in_reserve, sl.rest_seconds, sl.notes FROM set_logs sl JOIN exercises e "
        "ON e.id = sl.exercise_id WHERE sl.session_id = ? ORDER BY e.name, sl.set_number",
        (session_id,),
    ).fetchall():
        detail["sets"].append(dict(zip(cols, r)))
    return detail


# ---------- Meals ----------

def add_meal(conn, meal_date, item_name, kcal, protein_g=0, carbs_g=0, fat_g=0, source_tier="MANUAL", source_url=None):
    """Quick-add a meal item with macros and optional source tier."""
    _validate_iso_date(meal_date)
    if not str(item_name).strip():
        raise ValueError("item_name cannot be empty")
    if kcal < 0:
        raise ValueError("kcal must be >= 0")
    mid = new_id()
    conn.execute(
        "INSERT INTO meals (id, meal_date, item_name, kcal, protein_g, carbs_g, fat_g, source_tier, source_url) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (mid, meal_date, str(item_name).strip(), kcal, protein_g, carbs_g, fat_g, source_tier, source_url),
    )
    conn.commit()
    return mid


def daily_totals(conn, meal_date):
    """Sum kcal/macros for one day."""
    row = conn.execute(
        "SELECT COALESCE(SUM(kcal), 0), COALESCE(SUM(protein_g), 0), "
        "COALESCE(SUM(carbs_g), 0), COALESCE(SUM(fat_g), 0) FROM meals WHERE meal_date = ?",
        (meal_date,),
    ).fetchone()
    return {"kcal": row[0], "protein_g": round(row[1], 1), "carbs_g": round(row[2], 1), "fat_g": round(row[3], 1)}


def meals_for_day(conn, meal_date):
    """All meal rows for a day, newest first."""
    cols = [d[0] for d in conn.execute("SELECT * FROM meals LIMIT 0").description]
    rows = conn.execute(
        "SELECT * FROM meals WHERE meal_date = ? ORDER BY logged_at DESC", (meal_date,)
    ).fetchall()
    return [dict(zip(cols, r)) for r in rows]


# ---------- Weekly aggregation ----------

def weekly_summary(conn, week_start=None):
    """Aggregate a training week (Mon-Sun). Defaults to the week containing today.

    Returns sessions count, total volume (kg), sets logged, and per-day kcal sums.
    """
    today = date.today()
    monday = today - timedelta(days=today.weekday()) if week_start is None else date.fromisoformat(week_start)
    sunday = monday + timedelta(days=6)
    d0, d1 = monday.isoformat(), sunday.isoformat()

    n_sessions = conn.execute(
        "SELECT COUNT(*) FROM sessions WHERE session_date BETWEEN ? AND ?", (d0, d1)
    ).fetchone()[0]
    agg = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(weight_kg * reps), 0) FROM set_logs sl "
        "JOIN sessions s ON s.id = sl.session_id WHERE s.session_date BETWEEN ? AND ?",
        (d0, d1),
    ).fetchone()
    kcal_rows = conn.execute(
        "SELECT meal_date, SUM(kcal) FROM meals WHERE meal_date BETWEEN ? AND ? GROUP BY meal_date ORDER BY meal_date",
        (d0, d1),
    ).fetchall()
    return {
        "week_start": d0,
        "week_end": d1,
        "sessions": n_sessions,
        "sets_logged": agg[0],
        "volume_kg": round(agg[1], 1),
        "kcal_per_day": {r[0]: r[1] for r in kcal_rows},
    }


def _validate_iso_date(value):
    """Fail loudly on malformed dates (clean-code: no silent garbage)."""
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"date must be ISO YYYY-MM-DD, got {value!r}") from exc
