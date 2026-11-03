# Runbook

Local development, from a fresh clone. Requires Python 3.12 and
[uv](https://docs.astral.sh/uv/); everything else is resolved from the
lockfile.

## Set up

```bash
uv sync
uv run python apps/web/manage.py migrate
uv run python apps/web/manage.py seed
```

`seed` loads the fixed development dataset: 2 users, 8 technicians, 20
customers, 25 parts with stock, and 40 jobs spread across every status,
including invoiced ones. It refuses to run over existing data; use
`--reset` to wipe and reload. The dataset is deterministic — same rows,
same invoice totals, every time.

Seed accounts (password `dispatch-dev` for both):

| email | role |
|---|---|
| morgan@acme-dispatch.example | admin |
| casey@acme-dispatch.example | dispatcher |

## Run

```bash
uv run python apps/web/manage.py runserver
```

The web app is at <http://127.0.0.1:8000/>, the API under
`/api/v1`. The seed issues one API token, `acme-local-dev-token`, so you can
poke the API immediately:

```bash
curl -s http://127.0.0.1:8000/api/v1/jobs?status=completed \
  -H "Authorization: Bearer acme-local-dev-token"
```

Real tokens are issued from the web app (admin → API tokens); only a hash is
stored, and the plaintext is shown once at issue time.

## Test and lint

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

The suite needs no network and no services: SQLite is created per test run,
in memory. The whole thing runs in a few seconds; if it suddenly does not,
something is hitting the disk or the wire that should not be.

## Database

SQLite, file-backed at `apps/web/db.sqlite3`, created by migrations. There is
no separate database server to run. To start over:

```bash
rm apps/web/db.sqlite3
uv run python apps/web/manage.py migrate
uv run python apps/web/manage.py seed
```

Migrations live in `apps/web/accounts/migrations` and
`apps/web/records/migrations`. Never edit an applied migration; add a new one
(`manage.py makemigrations`) and check `makemigrations --check` stays quiet in
CI.
