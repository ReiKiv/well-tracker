"""Smoke test: schema + core layer end to end on SQLite.
Run: python3 tests/smoke_test.py  -> prints PASS/FAIL per step.
"""
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import db, queries  # noqa: E402


def main() -> int:
    failures = []

    def check(name, cond):
        print(("PASS " if cond else "FAIL ") + name)
        if not cond:
            failures.append(name)

    with tempfile.TemporaryDirectory() as tmp:
        os.environ["FITTRACKER_DB"] = str(Path(tmp) / "test.db")
        os.environ.pop("DATABASE_URL", None)
        conn = sqlite3.connect(os.environ["FITTRACKER_DB"])
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")

        applied = db.apply_migrations(conn)
        check("migrations applied (0001, 0002)", applied == [1, 2])

        ex_a = queries.list_exercises(conn, "GYM_A")
        ex_all = queries.list_exercises(conn)
        check("24 exercises seeded", len(ex_all) == 24)
        check("Gym A has 5 exercises", len(ex_a) == 5)

        sid = queries.create_session(conn, "2026-12-16", "GYM_C", "Smoker test", is_makeup=False)
        dl = next(e for e in ex_all if e["id"] == "deadlift")
        queries.log_set(conn, sid, dl["id"], 1, 40.0, 6, reps_in_reserve=2)
        queries.log_set(conn, sid, dl["id"], 2, 40.0, 6, reps_in_reserve=2)
        queries.log_set(conn, sid, dl["id"], 3, 40.0, 6, reps_in_reserve=3)
        detail = queries.get_session_detail(conn, sid)
        check("session detail has 3 sets", detail is not None and len(detail["sets"]) == 3)

        queries.add_meal(conn, "2026-12-16", "Rice (1 cup)", 205, 4, 45, 0.5, source_tier="OFFICIAL")
        queries.add_meal(conn, "2026-12-16", "Chicken siomai x8", 350, 30, 38, 7, source_tier="ESTIMATE")
        totals = queries.daily_totals(conn, "2026-12-16")
        check("daily totals sum kcal", totals["kcal"] == 555)
        check("daily totals sum protein", totals["protein_g"] == 34)

        summary = queries.weekly_summary(conn, "2026-12-14")
        check("weekly summary counts sessions", summary["sessions"] == 1)
        check("weekly volume computed", summary["volume_kg"] == 720.0)
        check("kcal per day mapped", summary["kcal_per_day"].get("2026-12-16") == 555)

        check("re-run migrations idempotent", db.apply_migrations(conn) == [])
        conn.close()

    print("-" * 40)
    if failures:
        print(f"{len(failures)} failure(s)")
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
