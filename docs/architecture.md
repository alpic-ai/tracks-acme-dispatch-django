# Architecture

Three installable pieces in one uv workspace:

```
packages/acme_core   the rules: status machine, scheduling, stock, pricing
apps/web             the Django project: settings, models, services, screens
apps/api             the JSON API, a Django app mounted at /api/v1
```

One Django project serves both surfaces. `apps/web` owns the settings module
(`acme_dispatch`), the persistence apps (`accounts`, `records`) and the HTML
screens (`web`); `apps/api` depends on it and adds the wire layer.

## acme_core

Pure Python, stdlib only — no Django, no ORM, no HTTP, no I/O. Everything the
business would recognise as a rule lives here: which status moves are legal,
when two appointments collide, what a job costs, which field values are
acceptable. It operates on plain values and dataclasses; callers fetch rows,
hand in values, and persist what comes back.

Two properties fall out of that:

- The rules are tested exhaustively without a database, so most of the suite
  runs in milliseconds.
- Neither the API nor the web app can drift, because neither contains a rule.
  A view that wants to bend one has nothing to bend — it can only call the
  same function everyone else calls.

Rule violations raise `DomainError` subclasses carrying the wire error code
(`validation_failed`, `schedule_conflict`, …). The API maps them to HTTP; the
web app renders them into forms and flash messages. Same rule, same words, both
doors.

## records and accounts (in apps/web)

`records` holds the domain tables, `accounts` the user and API token tables.
Models are deliberately dumb — fields, relations, `__str__` — and writes go
through `records/services/*`, thin orchestration that:

1. cleans input through `acme_core` (all field rules live there),
2. runs the cross-row checks the core cannot see (uniqueness, related rows),
3. persists inside a transaction where several rows must move together
   (job part + stock level, invoice + status flip).

Reads are ordinary querysets; there is nothing to protect on the way out.

Invoice line items are stored on `InvoiceRecord` as the exact JSON the API
serves. An invoice is a record of what was billed; recomputing lines from live
rows would let a later rate change restate an old bill. Snapshot at creation,
immutable after.

## apps/api

Token-authenticated JSON over the same services. The interesting parts:

- `serializers.py` builds every payload by hand, key by key, because key order
  and exact shapes are part of the API contract (`docs/domain.md`).
- `ApiView.dispatch` centralises auth, the admin gate, JSON body parsing, and
  the `DomainError` → error-body mapping, so resource views read as one line
  of lookup plus one service call.
- Unknown paths and unknown methods return the same JSON `not_found` body as a
  missing row; the published route table is the entire surface.

## web

Server-rendered Django templates, one small stylesheet, no JavaScript. Views
parse the POST into the same payload dicts the API receives and call the same
services; a `ValidationFailed` re-renders the form with the field messages the
core produced. There are no Django forms with validators on purpose — that
would be a second place where rules could live.

## Boundaries worth defending

- `acme_core` imports nothing outside the stdlib. If a change there needs
  Django, the change is in the wrong place.
- `records` never formats wire output; `api` never touches a rule; `web`
  never touches the database except through services and querysets.
- Money is integer cents end to end. `Decimal` appears only inside
  `acme_core.pricing`, and rounding happens in exactly one function.
