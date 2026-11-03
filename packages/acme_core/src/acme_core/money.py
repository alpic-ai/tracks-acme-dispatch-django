from decimal import ROUND_HALF_UP, Decimal

WHOLE_CENT = Decimal(1)


def round_cents(amount: Decimal | int) -> int:
    """Round to a whole cent, halves away from zero.

    decimal's ROUND_HALF_UP is away-from-zero, not the builtin round()'s
    half-to-even: 2666.5 has to land on 2667, and -0.5 on -1.
    """
    return int(Decimal(amount).quantize(WHOLE_CENT, rounding=ROUND_HALF_UP))
