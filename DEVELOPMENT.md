# Well Tracker — Development Documentation

**Project:** Workout & Calorie Tracker ("Well Tracker", internally *Fit Tracker / Project 2*)
**Version:** v0 (skeleton deployed to production) · **Date:** December 16, 2026
**Status:** Live at `well-tracker-mu.vercel.app` · Source: `github.com/ReiKiv/well-tracker`

## 1. Overview & Goals

A personal, phone-first workout and calorie logger built as a real companion app to the **Lean Build Workout Plan v2.5** — not a generic gym template. The living spec is the user's actual training plan: Mon Gym A (Push+Legs) / Wed Gym B (Pull+Core) / Fri Gym C (Full Body) / Sat calisthenics, 90-second strict rest, RPE logging as "reps in reserve."

**Primary goal:** log real workouts and meals from any device, anywhere — motivated by the owner being away from the home machine for days at a time.

**Definition of done (v0):** a session can be logged from a phone, survives restart, and is visible on the weekly dashboard.

## 2. Planning Phase

Decisions were locked *before* code, drawn from the project hub (`02-fit-tracker` in Lumo's Brain):

- **House pattern (shared DNA across the app suite):** thin skins (Flask) over solid data layers (one `core/` Python package + one database), zero duplicated logic. `core/` has no Flask imports.
- **Database Placement Matrix (LAW):** personal health logs may use a managed DB (Supabase) as an *accelerator, not a home*; financial/sensitive data is owned-DB-only and never enters this app. Exit ramp to self-hosted Postgres documented from day one.
- **Schema parity rule:** all schema changes ship as plain-SQL migration files runnable on both SQLite (dev) and Postgres (prod). No provider-specific types; TEXT primary keys; app-generated UUIDs.
- **Spec sourcing:** the exercise catalog is seeded directly from Lean Build v2.5 — all 24 exercises with target sets, rep ranges, and rest times. RPE stored as reps-in-reserve, matching the plan's convention.
- **Feature scope for v0 (deliberately cut):** workout logging, meal quick-add with macro totals, weekly aggregation dashboard, single-user login gate. Deferred: nutrition dataset bulk import, multi-week trends, CLI skin, AI layer.

## 3. Resources Used

| Resource | Role | Cost |
|---|---|---|
| Python 3.12 / Flask 3 | Backend framework | Free |
| SQLite (WAL mode) | Development database | Free |
| Supabase Postgres | Production database (transaction pooler) | Free tier |
| Vercel | Serverless hosting (Python function) | Free Hobby tier |
| GitHub | Source control, CI deploy trigger | Free |
| Jinja2 + vanilla CSS | Server-rendered phone-first UI, no JS framework, no trackers | Free |
| Lean Build Plan v2.5 + Progress Tracker | Living requirements spec | — |
| PH Restaurant Nutrition Dataset (compiled) | Planned Phase-2 import (schema ready: source tiers OFFICIAL/QC_LABEL/THIRD_PARTY/ESTIMATE) | — |

Research performed during development: serverless Python hosting comparison (Vercel vs Render vs Railway vs Fly.io — Fly.io eliminated for dropping its free tier; Render rejected for 15-min sleep cold starts).

## 4. Architecture & Components

```
core/            Logic layer (zero Flask imports)
  db.py          Engine switch (SQLite ⇄ Postgres) via DATABASE_URL; migration runner
  queries.py     CRUD: sessions, set logs, meals, weekly aggregation
app/             Thin Flask skin
  __init__.py    App factory, 6 routes, cross-engine adapter, serverless path shim
  templates/     6 Jinja templates (login, dashboard, log workout, session detail, meals)
migrations/      Plain .sql, ordered, idempotent (0001 schema, 0002 exercise seed)
api/index.py     Vercel serverless entrypoint
tests/           smoke_test.py — end-to-end core + Flask checks
data/            Dev SQLite (gitignored)
```

Key patterns:
- **Cross-engine adapter** — `queries.py` speaks the sqlite3 style (`?` placeholders); a wrapper translates to psycopg2 (`%s`) so one code path serves both engines.
- **Boot-softly error handling** — the app never crashes at import on a DB failure; it stores the error and serves a readable 503, with `/healthz` reporting diagnostics (URL presence, parsed host/port — no secrets).
- **WSGI path shim** — reconstructs the original request path from the `?orig=` parameter injected by `vercel.json` rewrites.

## 5. Development Steps (chronological)

1. Memory recall & scope confirmation — pulled prior decisions from project hub; realistic same-day launch plan agreed.
2. Hosting research — Fly.io free tier gone (Dec 2026); selected Vercel serverless for backend + frontend, Supabase for DB.
3. Scaffolded repo structure, `.gitignore`, `requirements.txt`, `.env.example`.
4. Wrote portable SQL migrations; seeded 24-exercise catalog from Lean Build v2.5.
5. Built `core/` package; wrote end-to-end smoke test — **10/10 PASS** on first full run (after fixing one binding-count bug the test caught).
6. Built Flask skin + 6 templates; ran 11 integration checks through the test client — **11/11 PASS**.
7. Verified live over HTTP on LAN binding (`0.0.0.0:7860`): healthz, login flow, dashboard render.
8. Created private GitHub repo `well-tracker`; pushed in batches after a mega-request failed to parse (see §7).
9. Wired Vercel + Supabase; iteratively debugged production until the login page rendered on production.
10. Flipped repo public (workaround for Vercel GitHub-app permissions); documented trade-off.

## 6. Constraints

- **Zero budget** — every service on a free tier; no paid APIs.
- **Low-spec target hardware** (<500 MB RAM philosophy carried from the app-suite constraints) — no Docker, no VMs.
- **Privacy-first** — no CDNs, trackers, or third-party analytics; single-user auth gate in front of health data.
- **PEP 668 (Arch Linux)** — system Python is externally managed; all local work happens inside a venv.
- **Schema parity** — the same SQL migrations must run identically on SQLite and Postgres (exit-clause LAW).
- **Sandboxed build host quirks** — no pip/git in the sandbox environment; dependency installs and pushes done via alternate channels (vendored wheels, GitHub API).
- **Single-user assumptions** — no notification features in v0; no multi-tenancy anywhere.

## 7. Repeated Mistakes & Lessons (process log)

1. **Mega-request pushes.** Pushing the entire project in one API call failed to parse. → House law minted: *batch pushes, never mega-requests.*
2. **Hand-retyping verified code.** Twice, a syntactically valid local file was retyped into a push payload and introduced new errors (an indentation slip; a missing closing paren) — each costing a full deploy cycle. → House law minted: *push only verified bytes; the tested file is the source of truth, never fingers.*
3. **Assumed success without verification.** Early on, a repo creation was reported as done before it actually happened. → Every operation since is verified by returned SHA/commit before being reported.
4. **Env-var baking assumptions.** Changed Vercel env vars twice without immediately redeploying, expecting instant effect. → Rule: env vars are inert until consumed by a deployment; always pair edit → redeploy → verify.

## 8. Problems Encountered & Solutions

| # | Symptom | Root cause | Solution |
|---|---|---|---|
| 1 | 404 on every route | Legacy `builds`+`routes` config rejected by modern Vercel; function never built | Dropped `builds`; modern `rewrites` only |
| 2 | `500 FUNCTION_INVOCATION_FAILED` | App crashed at import (DB connect) with opaque error | Boot-softly pattern: catch, store, serve readable 503; `/healthz` diagnostics |
| 3 | Error at `localhost:5432` | `DATABASE_URL` absent/unparseable in runtime | Diagnostics endpoint revealing env-var plumbing; corrected variable entry (Production ticked) |
| 4 | `Cannot assign requested address` at IPv6 host | Supabase direct host is IPv6-only; Vercel runtime lacks IPv6 egress | Switched to Supabase **transaction pooler** (IPv4, port 6543) |
| 5 | 404 (Werkzeug page) on every route again | Vercel forwards the *rewritten destination path* (`/api/index`), not the browser URL | WSGI shim inside app factory strips `/api/index` prefix |
| 6 | 302 redirect loop to `/login` | Shim collapsed every request to `/` — original URL unrecoverable from PATH_INFO | `vercel.json` rewrites carry original path as `?orig=` param; shim reconstructs real route (tested 8/8 locally with simulated paths) |
| 7 | Vercel SSO prompt on phone | User browsed a hash-preview deployment URL (protected by default) | Directed to production domain `well-tracker-mu.vercel.app` (verified anonymously reachable, HTTP 200) |

## 9. Deployment & Operations

- **Production URL:** `https://well-tracker-mu.vercel.app` (preview/hash URLs require Vercel SSO by design).
- **Environment variables (Vercel, Production):** `DATABASE_URL` (Supabase pooler, password percent-encoded — `@`→`%40`), `SECRET_KEY`, `APP_USERNAME`, `APP_PASSWORD`.
- **Health check:** `/healthz` → `{"status": "ok"}`; degraded state self-reports error + URL diagnostics.
- **Migrations:** applied idempotently at every boot; adding a migration file is enough.
- **Known ops debt (tracked):** rotate the Supabase DB password and refresh `DATABASE_URL`; revert repo to private once Vercel GitHub-app permissions are granted properly; weekly `pg_dump` export job (per exit-clause) not yet scheduled.
- **Local dev:** `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python run.py` → binds `0.0.0.0:7860`, local SQLite; fresh `git clone` recommended to replace pre-deploy local copies (drift occurred during the deploy session).

## 10. Roadmap (Sprint backlog)

- [ ] First production data entry logged (Dec 16 Gym C session) — rollout gate
- [ ] Rotate Supabase password; redeploy with refreshed `DATABASE_URL`
- [ ] Repo back to private + proper Vercel GitHub-app scoping
- [ ] PH Restaurant Nutrition Dataset import (schema ready: source-tier column shipped in v0)
- [ ] Weekly pg_dump export job (systemd timer, per exit-clause)
- [ ] Multi-week trend charts (Chart.js, self-hosted file)
- [ ] Optional: Tailscale-only self-hosted deployment on home hardware (Phase 2 of access strategy)

---

*Built as Project 2 of the WarMachine app suite — modular by design, portable by law, and deployed end-to-end (scaffold → cloud production) in a single working session.*
