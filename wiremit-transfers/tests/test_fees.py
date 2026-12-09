from decimal import Decimal
import pytest

from app.fees import calculate_fee, parse_amount


@pytest.mark.parametrize(
    "amount, expected_fee",
    [
        ("10.00", Decimal("2.00")),
        ("50.00", Decimal("2.00")),
        ("66.67", Decimal("2.00")),
        ("100.00", Decimal("3.00")),
        ("1000.00", Decimal("30.00")),
    ],
)
def test_calculate_fee_expected_cases(amount, expected_fee):
    assert calculate_fee(amount) == expected_fee


def test_calculate_fee_rounds_half_up():
    # 75.50 * 0.03 = 2.265 -> rounds to 2.27
    assert calculate_fee(Decimal("75.50")) == Decimal("2.27")


def test_calculate_fee_rejects_invalid_values():
    with pytest.raises(ValueError):
        calculate_fee(0)
    with pytest.raises(ValueError):
        calculate_fee(-10)
    with pytest.raises(ValueError):
        calculate_fee(True)
    with pytest.raises(ValueError):
        calculate_fee("abc")


def test_parse_amount_bounds():
    assert parse_amount("10") == Decimal("10.00")
    assert parse_amount(1000) == Decimal("1000.00")

    with pytest.raises(ValueError):
        parse_amount("9.99")
    with pytest.raises(ValueError):
        parse_amount("1000.01")
    with pytest.raises(ValueError):
        parse_amount("25.123")
