"""Database engine + migration runner.

Opens SQLite (dev) or Postgres (Supabase prod) purely from DATABASE_URL,
then applies plain-SQL migrations in order. Schema parity rule: the same
migration files must run on both engines (exit-clause.md).
"""
import os
import sqlite3
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


def get_connection():
    """Return a DB connection. Defaults to local SQLite; uses Postgres when
    DATABASE_URL is set (production / Supabase). Raises loudly if the URL
    scheme is unsupported."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        db_path = os.environ.get("FITTRACKER_DB", "").strip()
        if db_path:
            path = Path(db_path)
        else:
            db_dir = Path(__file__).resolve().parent.parent / "data"
            db_dir.mkdir(parents=True, exist_ok=True)
            path = db_dir / "fittracker.db"
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path)
        conn.execute("PRAGMA foreign_keys = ON;")
        # WAL: readers never blocked while a write is in flight.
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn
    if url.startswith("postgres"):
        # Imported lazily so dev machines don't need psycopg2 installed.
        import psycopg2  # noqa: PLC0415

        parsed = _parse_postgres_url(url)
        return psycopg2.connect(**parsed)
    raise ValueError(
        f"Unsupported DATABASE_URL scheme: {url.split(':')[0]!r}. "
        "Expected postgres:// (Supabase) or empty for local SQLite."
    )


def _parse_postgres_url(url: str) -> dict:
    """Convert postgresql://user:pass@host:port/db into psycopg2 kwargs.
    Userinfo is percent-decoded, so special characters in passwords (@, :, !)
    must be percent-encoded in the URL itself (e.g. @ -> %40)."""
    from urllib.parse import unquote, urlparse

    if url.startswith("postgresql+psycopg2://"):
        url = url.replace("postgresql+psycopg2://", "postgresql://", 1)
    parts = urlparse(url)
    dbname = parts.path.lstrip("/") or "postgres"
    return {
        "host": parts.hostname or "localhost",
        "port": parts.port or 5432,
        "user": unquote(parts.username) if parts.username else "postgres",
        "password": unquote(parts.password) if parts.password else "",
        "dbname": dbname,
    }


def _statements(script: str) -> list[str]:
    """Split a .sql file into executable statements (naive but adequate:
    our files contain no stored procedures or semicolons in strings)."""
    out = []
    buf = []
    for line in script.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        buf.append(line)
        if stripped.endswith(";"):
            out.append("\n".join(buf).strip())
            buf = []
    if buf and "".join(buf).strip():
        out.append("\n".join(buf).strip())
    return out


def apply_migrations(conn) -> list[int]:
    """Apply pending migration files exactly once, in filename order.
    Returns the list of newly applied versions. Idempotent: re-running is a no-op."""
    MIGRATIONS_DIR.mkdir(exist_ok=True)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        " version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    conn.commit()
    applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
    applied_new = []
    files = sorted(p for p in MIGRATIONS_DIR.glob("*.sql") if p.name != ".gitkeep")
    for path in files:
        version = int(path.name.split("_")[0])
        if version in applied:
            continue
        script = path.read_text(encoding="utf-8")
        for stmt in _statements(script):
            lowered = stmt.lower()
            if lowered.startswith("pragma "):
                continue  # pragmas are SQLite-only niceties; skip on Postgres
            conn.execute(stmt)
        conn.execute(
            "INSERT INTO schema_migrations (version) VALUES (?)", (version,)
        )
        conn.commit()
        applied_new.append(version)
    return applied_new
