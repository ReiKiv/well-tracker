# Well Tracker

Personal workout + calorie logger built on the real Lean Build v2.5 plan
(Mon Gym A Push+Legs / Wed Gym B Pull+Core / Fri Gym C Full Body / Sat calisthenics).
Phone-first, private, zero-budget.

## Stack

- Backend: Python 3.12+ / Flask 3 (thin skin — all logic in `core/`)
- DB: SQLite (dev, WAL) → Supabase Postgres (prod) — same plain-SQL migrations
- Frontend: server-rendered Jinja templates, no JS framework, no trackers
- Hosting: private GitHub repo → Vercel serverless + Supabase Postgres

## Layout

```
core/          logic layer (no Flask imports) — db.py, queries.py
app/           Flask skin — routes + templates
migrations/    plain .sql files, applied in order, idempotent
api/           Vercel serverless entrypoint
vercel.json    serverless function config
run.py         LAN dev launcher (binds 0.0.0.0:7860)
tests/         smoke_test.py — end-to-end core + Flask checks
data/          dev SQLite (gitignored)
```

## Run locally (LAN)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env    # edit SECRET_KEY + login creds
.venv/bin/python run.py
```

App listens on `0.0.0.0:7860` — from your phone on the same Wi-Fi: `http://<WarMachine-LAN-IP>:7860`

## Deploy (Vercel + Supabase)

Set env vars in Vercel project settings:

- `DATABASE_URL` — Supabase Postgres connection string
- `SECRET_KEY`, `APP_USERNAME`, `APP_PASSWORD` — auth credentials

## Tests

```bash
python3 tests/smoke_test.py   # expects ALL PASS
```

## Data policy

Per exit-clause.md (Lumo's Brain/30-projects/02-fit-tracker): health logs may use
Supabase interim; schema stays plain SQL; weekly exports to NAS once wired.
