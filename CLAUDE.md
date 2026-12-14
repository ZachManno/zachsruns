# CLAUDE.md — working notes for Claude on Zach's Runs

Read `AGENTS.md` first for app context (features, roles, run lifecycle, email system).
This file covers what AGENTS.md doesn't: how the environments are really wired, and how to test.

## Database: same code, two engines

SQLAlchemy (Flask-SQLAlchemy) is the ORM in **both** local and production. Only the URL changes,
chosen in `backend/database.py::get_database_url()`:

| Env | Engine | How it's picked |
|---|---|---|
| Local (`python3 app.py`) | SQLite `backend/instance/zachs_runs.db` | no Postgres var in `backend/.env` → `sqlite:///zachs_runs.db` |
| Vercel (prod **and preview**) | Neon Postgres via psycopg2 | `STORAGE_POSTGRES_URL` (also checks `POSTGRES_URL`, `DATABASE_URL`) |

Consequences:
- Any query/feature must work on **both** SQLite and Postgres (watch: booleans, date/time types,
  case-sensitive `LIKE`, JSON stored as text, `ALTER TABLE` syntax).
- There is no migration tool. Schema changes = `db.create_all()` (new tables only) plus hand-written
  `ALTER TABLE ... ` blocks in `init_db()` wrapped in try/rollback. These run on **every cold start**,
  so they must be idempotent and safe on Postgres. A new column on an existing table needs one.
- `init_db()` also rewrites the `zmann` admin row (password from `ADMIN_PASSWORD`) and seeds locations.
- AGENTS.md's env section says `DATABASE_URL`; Vercel actually provides `STORAGE_POSTGRES_URL`.

## ⚠️ Vercel previews share production

Every Vercel env var (DB, `RESEND_API_KEY`, QStash, `FRONTEND_URL`) targets production, preview AND
development. So a preview deployment:
- reads/writes the **production Neon database**, and runs `init_db()` schema changes against it on cold start;
- sends **real emails to real users** (the local-only recipient filter doesn't apply on Vercel).

Rule: on preview URLs only *look* (load pages, read data). Don't create/edit/complete/delete runs,
RSVP, send announcements, or sign up. Do functional testing locally. If a PR changes the schema,
say so in the PR and get Zach's OK before it's deployed anywhere, previews included.

## Zach's local setup (on his Mac)

- Backend: `cd backend && python3 app.py` → http://localhost:5001 (own `backend/venv`, Python 3.12)
- Frontend: `cd frontend && npm run dev` → http://localhost:3000 (`NEXT_PUBLIC_API_URL=http://localhost:5001`)
- `backend/.env`: `LOCAL_USE_QSTASH=false`, `FRONTEND_URL=http://localhost:3000`, Resend key **is set**.
  Locally, emails are filtered to an allowlist of real accounts in `utils/email.py::_filter_recipients_for_local`
  (`zmann` and a few others) — so local actions that send email **do email Zach**.
- Seed/test data: `testing/populate_test_users.py` creates verified users (`alec`, `steve`, `testuser1`…`testuser7`,
  `plusoneguy`, …), all with password `testing`, emails `<username>@test.com`. `testing/` is gitignored.
- Don't write to his running servers' DB (`backend/instance/zachs_runs.db`) without asking; it's his dev data.

## How Claude tests

**Claude Code desktop on Zach's Mac (Bash runs on the Mac itself).**
- Zach's own servers are usually already running: backend on `127.0.0.1:5001`, frontend on `:3000`. Don't stop or
  restart them; they're his.
- Private backend for testing: copy the DB and run Flask from `backend/venv` (Python 3.12; system `python3` is 3.10,
  so don't use it for the backend) on another port (e.g. 5055), pointed at the copy, with
  `RESEND_API_KEY`/QStash vars unset so nothing is emailed. Stop only the process you started.
- Node: Vercel builds with Node 24.x (`frontend/package.json` engines). Zach's Mac matches it with nvm (default 24);
  Homebrew's Node 21 is still installed underneath, so a shell that hasn't loaded `~/.bash_profile` may show v21.
  Don't `brew install node@24`: Homebrew has no bottles for his macOS 14 and would compile LLVM from source.
- `frontend/next-env.d.ts` shows as modified after `next dev` (`.next/dev/types` path). It's generated noise: don't commit it.

**Backend in the Linux VM (Cowork / `device_bash`), not on Zach's ports:**
```bash
cp ~/mnt/ZachsRuns/backend/instance/zachs_runs.db ~/zr-test/zachs_runs.db   # fresh copy of his data
nohup ~/zr-test/run_backend.sh > ~/zr-test/backend.log 2>&1 &                # serves :5055
curl -s localhost:5055/api/health
TOKEN=$(curl -s -X POST localhost:5055/api/auth/login -H 'Content-Type: application/json' \
  -d '{"username":"testuser1","password":"testing"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')
```
`run_backend.sh` uses the VM venv `~/zr-venv`, points SQLAlchemy at the copy, and unsets `RESEND_API_KEY`/QStash
so no email is sent. Admin login is `zmann` with `ADMIN_PASSWORD` from `backend/.env` (read it in-shell, never print it).
If the VM was reset: recreate `~/zr-venv` (`python3 -m venv ~/zr-venv && ~/zr-venv/bin/pip install -r backend/requirements.txt`)
and `~/zr-test/run_backend.sh` (see git history of this file / ask Claude to rebuild it).

**Frontend.**
- Type-check: `cd frontend && npx tsc --noEmit -p .` (works in the VM with the existing node_modules).
- `npm run dev`/`build` can't run in the VM: `node_modules` has macOS-native Next/SWC binaries. Don't reinstall
  them in place — that would break Zach's Mac setup.
- UI checks: use **Claude in Chrome** (Zach's real Chrome). It's already logged in to the local app as `zmann`
  (token in localStorage), so admin pages are reachable without typing a password. Browse freely; anything that
  writes data or sends email (create/edit/complete/delete run, Remind, RSVP, verify, announcements) needs Zach's OK
  first, since it hits his dev DB and emails him. For a non-admin view, log in in a separate profile/incognito-like
  flow as `testuser1` / `testing` — logging out of `zmann` would end Zach's own session.
- The Claude desktop **built-in browser** can't be used for the app: it blocks the page's cross-port
  fetches to :5001 (`ERR_BLOCKED_BY_CLIENT`), so every API call fails there.
- Vercel previews render the real UI, but see the warning above — read-only.

## Git / deploy workflow

- Repo: `github.com/ZachManno/zachsruns`, default branch `master`. Vercel project `zachsruns`
  (team `team_Thq7h9AKurxwXhssROstOMGW`, project `prj_TcbqdeE16fx9GHWPvZGiRtN8DmCW`). Push to `master` = production deploy.
- Claude works on a branch per change in its cloud clone, pushes, opens a PR (→ Vercel preview).
  Zach merges; then `git pull` on his Mac. In a local Claude Code session, ask Zach which branch to use before editing.
- How Vercel builds it: the project's Root Directory is `frontend/`, and the real config is `frontend/vercel.json`
  (the README's "vercel.json in root" is out of date). The build copies `../backend` into `frontend/backend`;
  `/api/*` is rewritten to the single Python function `frontend/api/index.py` (imports `backend/app.py`, 30s max
  duration, deps in `frontend/api/requirements.txt`). A backend dependency must be added there too, not only to
  `backend/requirements.txt`.
- On Vercel, no `NEXT_PUBLIC_API_URL` is set: the frontend calls `/api` on its own origin.
- Previews have Vercel SSO protection (everything except `zachsruns.vercel.app`). Read them with the Vercel MCP
  (`web_fetch_vercel_url` / `get_access_to_vercel_url`), not a plain fetch.
- Production debugging (read-only): Vercel MCP `get_runtime_errors` then `get_runtime_logs` for project
  `prj_TcbqdeE16fx9GHWPvZGiRtN8DmCW`; build failures via `list_deployment_events`. Never decrypt env values.
- The VM shell on Zach's Mac can't `git push` (blocked); it can fetch/commit locally.
- Gitignored local-only files: `*_PLAN.md`, `DEPLOYMENT_CHECKLIST.md`, `testing/`, `.cursor/`, `neon-details.env`, `backend/.env`.

## Features newer than AGENTS.md

- **Private groups / private runs**: `PrivateGroup`, `PrivateGroupMember` models; `backend/routes/private_groups.py`
  (`/api/private-groups`); pages `frontend/app/private-runs/`, `frontend/app/admin/private-groups/`. Who can see
  which runs is decided in `backend/utils/run_access.py`.
- **Drop requests** (late drops): `DropRequest` model, `backend/utils/drop_requests.py`, `frontend/lib/dropLock.ts`.
- **Password reset**: `frontend/app/forgot-password/`, `frontend/app/reset-password/`.
- **Locations page**: `frontend/app/locations/`. **Light/dark theme**: `frontend/lib/theme.ts`.
- Bulk emails (run created, announcement) are published to QStash in a batch. A per-email serial loop timed out
  the 30s function and caused "String did not match expected pattern" in Safari (fixed in PR #2).

## Conventions

- New endpoint: route in `backend/routes/<bp>.py` → client fn in `frontend/lib/api.ts` → types in `frontend/types/index.ts`.
- Dates: run `date` is date-only; "today" must come from `utils/app_time.local_today()` (America/New_York), never `date.today()`.
- Late drop window logic exists in both `Run.is_late_drop_window()` (backend) and `frontend/lib/dropLock.ts` — keep them in sync.
- Small community app: keep UI simple, mobile-first, orange/black/wood theme, light + dark mode.
