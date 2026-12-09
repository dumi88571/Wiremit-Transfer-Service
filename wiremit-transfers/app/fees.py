from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MIN_AMOUNT = Decimal("10.00")
MAX_AMOUNT = Decimal("1000.00")
FEE_RATE = Decimal("0.03")
MIN_FEE = Decimal("2.00")
TWO_PLACES = Decimal("0.01")


def parse_amount(raw_value):
    """Validate and normalize a transfer amount into a 2-decimal Decimal."""
    if raw_value is None or isinstance(raw_value, bool):
        raise ValueError("Amount is required and must be a number.")

    try:
        amount = Decimal(str(raw_value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError("Amount must be a valid number.")

    if not amount.is_finite():
        raise ValueError("Amount must be a valid finite number.")

    # Reject values with fractional cents (e.g. 10.125)
    if amount.as_tuple().exponent < -2:
        raise ValueError("Amount cannot have more than 2 decimal places.")

    if amount < MIN_AMOUNT or amount > MAX_AMOUNT:
        raise ValueError("Amount must be between USD 10.00 and USD 1,000.00.")

    return amount.quantize(TWO_PLACES)


def calculate_fee(amount):
    """Calculate the transfer fee: 3% of amount, minimum USD 2.00."""
    if isinstance(amount, bool):
        raise ValueError("Amount must be a number.")

    try:
        dec_amount = Decimal(str(amount))
    except (InvalidOperation, ValueError):
        raise ValueError("Amount must be a valid number.")

    if not dec_amount.is_finite() or dec_amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    # Use Decimal so amounts like 66.67 round cleanly to 2.00 instead of float drift
    fee = (dec_amount * FEE_RATE).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    if fee < MIN_FEE:
        fee = MIN_FEE

    return fee
