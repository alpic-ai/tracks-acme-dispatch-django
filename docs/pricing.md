# Pricing

How a completed job turns into an invoice record. The authoritative field-level
statement is `docs/domain.md` §Pricing; the engine is `acme_core/pricing.py`;
the conformance fixture is `packages/acme_core/testdata/pricing-cases.json`.

All money is integer cents. Rounding is always half away from zero to a whole
cent — not banker's rounding, which is what Python's builtin `round()` would
give you. `acme_core.money.round_cents` is the only place rounding happens.

## Labor

Each appointment on the job becomes one labor line:

```
hours × technician.hourly_cost_cents × 1.6   → rounded to whole cents
```

`hours` is the exact duration of the appointment as a decimal — a 100-minute
visit bills 5/3 of an hour, not 1.67. The 1.6 markup is the shop's labor
multiplier over the technician's cost rate.

If the appointment **starts** on a Saturday or Sunday in UTC, the already-
rounded line is multiplied by 1.15 and rounded again. The surcharge is per
appointment: a job with a Friday visit and a Sunday visit surcharges only the
Sunday line. The line's `weekend` flag records that this happened.

## Parts

Each job part becomes one part line: `quantity × unit_price_cents`. Both are
integers, so nothing rounds. The price is the one captured when the part was
recorded on the job — a catalog price change later does not restate the line.

## Total

```
labor_cents = sum of labor lines (surcharge included)
parts_cents = sum of part lines
total_cents = labor_cents + parts_cents
```

If the job's priority is `urgent`, the rounded total is multiplied by 1.10 and
rounded once more. This is the last step and applies to the total only; the
line amounts and the labor/parts subtotals stay as billed, which is why an
urgent invoice's total is not the sum of its parts.

`low` and `normal` add nothing.

## Worked example (conformance case 4)

1.5 h at 8000¢/h on a weekday, three parts at 1299¢, urgent:

```
labor: 1.5 × 8000 × 1.6      = 19200
parts: 3 × 1299              =  3897
subtotal                     = 23097
urgent: 23097 × 1.1          = 25406.7 → 25407
```

Case 6 shows the rounding rule doing real work: 0.5 × 3333 × 1.6 = 2666.4,
which lands on 2666 — and would land there under banker's rounding too, but
2666.5 would not, which is why the rule is pinned.

## Ordering on the invoice

Labor lines first, by appointment start then appointment id; part lines after,
by job-part id. The labor description renders hours quantized to two decimals
with trailing zeros stripped (`2h`, `1.5h`, `0.33h`); the label is display
only and never feeds the math.
