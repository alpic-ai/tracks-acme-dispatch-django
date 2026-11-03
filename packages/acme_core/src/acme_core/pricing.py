from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from acme_core.enums import LineKind, Priority
from acme_core.money import round_cents
from acme_core.scheduling import as_utc, hours_between, is_weekend

LABOR_MARKUP = Decimal("1.6")
WEEKEND_SURCHARGE = Decimal("0.15")
URGENT_SURCHARGE = Decimal("0.10")


@dataclass(frozen=True, slots=True)
class LaborItem:
    appointment_id: int
    technician_name: str
    hourly_cost_cents: int
    start: datetime
    end: datetime

    @property
    def hours(self) -> Decimal:
        return hours_between(self.start, self.end)

    @property
    def weekend(self) -> bool:
        return is_weekend(self.start)


def labor_amount(item: LaborItem) -> int:
    base = round_cents(item.hours * item.hourly_cost_cents * LABOR_MARKUP)
    if not item.weekend:
        return base
    # The surcharge lands on the rounded line, not on the raw product, so the
    # two roundings are visible on the invoice as two separate steps.
    return round_cents(base * (1 + WEEKEND_SURCHARGE))


@dataclass(frozen=True, slots=True)
class PartItem:
    job_part_id: int
    sku: str
    name: str
    quantity: int
    unit_price_cents: int


def part_amount(item: PartItem) -> int:
    # Both operands are already whole cents, so there is nothing to round.
    return item.quantity * item.unit_price_cents


@dataclass(frozen=True, slots=True)
class LineItem:
    kind: LineKind
    description: str
    quantity: Decimal
    unit_cents: int
    amount_cents: int
    weekend: bool


@dataclass(frozen=True, slots=True)
class PricedInvoice:
    labor_cents: int
    parts_cents: int
    total_cents: int
    line_items: tuple[LineItem, ...]


def format_hours(hours: Decimal) -> str:
    """Hours as they read on an invoice: 2, 1.5, 0.25.

    Two decimals is the finest granularity worth printing; the amount is still
    computed from the exact duration, so a label never drives a total.
    """
    return f"{hours.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP).normalize():f}"


def quantity_number(value: Decimal) -> int | float:
    """`quantity` as JSON wants it: 3, not 3.0 and not "3".

    Fractional quantities become the nearest float64. Every stack's JSON writer
    prints the shortest round-trip form of a double, so a repeating duration like
    twenty minutes reads 0.3333333333333333 in all five implementations.
    """
    if value == value.to_integral_value():
        return int(value)
    return float(value)


def line_item_payload(line: LineItem) -> dict:
    return {
        "kind": line.kind.value,
        "description": line.description,
        "quantity": quantity_number(line.quantity),
        "unit_cents": line.unit_cents,
        "amount_cents": line.amount_cents,
        "weekend": line.weekend,
    }


def labor_line(item: LaborItem) -> LineItem:
    day = as_utc(item.start).date().isoformat()
    return LineItem(
        kind=LineKind.LABOR,
        description=f"{item.technician_name} — {format_hours(item.hours)}h on {day}",
        quantity=item.hours,
        unit_cents=item.hourly_cost_cents,
        amount_cents=labor_amount(item),
        weekend=item.weekend,
    )


def part_line(item: PartItem) -> LineItem:
    return LineItem(
        kind=LineKind.PART,
        description=f"{item.sku} — {item.name}",
        quantity=Decimal(item.quantity),
        unit_cents=item.unit_price_cents,
        amount_cents=part_amount(item),
        weekend=False,
    )


def price_invoice(
    *, priority: Priority, labor: Iterable[LaborItem], parts: Iterable[PartItem]
) -> PricedInvoice:
    labor_lines = [
        labor_line(item)
        for item in sorted(labor, key=lambda item: (as_utc(item.start), item.appointment_id))
    ]
    part_lines = [part_line(item) for item in sorted(parts, key=lambda item: item.job_part_id)]
    labor_cents = sum(line.amount_cents for line in labor_lines)
    parts_cents = sum(line.amount_cents for line in part_lines)
    total_cents = labor_cents + parts_cents
    if priority is Priority.URGENT:
        # Last step, and on the total alone: the line amounts stay as billed.
        total_cents = round_cents(total_cents * (1 + URGENT_SURCHARGE))
    return PricedInvoice(
        labor_cents=labor_cents,
        parts_cents=parts_cents,
        total_cents=total_cents,
        line_items=tuple(labor_lines + part_lines),
    )
