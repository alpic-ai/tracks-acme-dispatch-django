# Acme Dispatch

Field-service operations: schedule jobs, assign technicians, track parts, and
record what to bill. Internal tool — accounts are created by an admin, there is
no public signup.

## Quickstart

```sh
uv sync
uv run python apps/web/manage.py migrate && uv run python apps/web/manage.py seed
uv run python apps/web/manage.py runserver
```

Sign in at <http://127.0.0.1:8000/> as `morgan@acme-dispatch.example` /
`dispatch-dev` (admin) or `casey@acme-dispatch.example` / `dispatch-dev`
(dispatcher). The JSON API lives under `/api/v1`; the seed issues the token
`acme-local-dev-token` for local use.

## Packages

| Path | Contents |
|---|---|
| `packages/acme_core` | The domain: status machine, scheduling conflicts, stock rules, pricing, field validation. No framework imports, no I/O. |
| `apps/web` | The Django project: models and migrations (`records`, `accounts`), the service layer every write goes through, and the server-rendered screens (`web`). |
| `apps/api` | The JSON API mounted at `/api/v1`: bearer-token auth, pagination, and hand-built payloads matching the wire contract. |

## Docs

- `docs/domain.md` — the field-level contract: every entity, its rules, and
  the exact error codes and messages.
- `docs/architecture.md` — package boundaries and why they sit where they do.
- `docs/pricing.md` — how a completed job becomes an invoice record.
- `docs/runbook.md` — running, seeding, and testing locally.

## Tests

```sh
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

The suite runs offline against in-memory SQLite.
