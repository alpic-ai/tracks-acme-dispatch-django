from acme_core.errors import InsufficientStock, ValidationFailed


def adjust(quantity_on_hand: int, delta: int) -> int:
    """The quantity a stock level should hold after `delta` is applied.

    A rejected adjustment writes nothing because there is nothing to write: the
    caller persists the returned value or it persists nothing at all.
    """
    if delta == 0:
        raise ValidationFailed("delta must not be zero")
    result = quantity_on_hand + delta
    if result < 0:
        raise InsufficientStock("not enough stock on hand")
    return result


def check_quantity(quantity: int) -> None:
    if quantity < 1:
        raise ValidationFailed("quantity must be greater than zero")


def consume(quantity_on_hand: int, quantity: int) -> int:
    check_quantity(quantity)
    return adjust(quantity_on_hand, -quantity)


def release(quantity_on_hand: int, quantity: int) -> int:
    check_quantity(quantity)
    return adjust(quantity_on_hand, quantity)
