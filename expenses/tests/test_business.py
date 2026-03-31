from decimal import Decimal

from expenses.services import business


def test_equal_split_owed():
    owed = business.calculate_owed_per_participant(
        Decimal("100.00"),
        {"a": Decimal("1"), "b": Decimal("1"), "c": Decimal("1")},
    )
    assert len(owed) == 3
    assert sum(owed.values(), start=Decimal("0")) == Decimal("100.00")


def test_net_balance_payer_not_participant():
    snaps = [
        business.ExpenseSnapshot(
            expense_id="e1",
            amount=Decimal("100"),
            participants={"a": Decimal("1"), "b": Decimal("1")},
            payers={"c": Decimal("100")},
        )
    ]
    bal = business.calculate_net_balances(snaps)
    assert bal["c"]["net_balance"] == Decimal("100.00")
    assert bal["a"]["net_balance"] == Decimal("-50.00")
    assert bal["b"]["net_balance"] == Decimal("-50.00")


def test_settlements_simple():
    net = {
        "a": Decimal("30.00"),
        "b": Decimal("-30.00"),
    }
    s = business.generate_settlements(net)
    assert len(s) == 1
    assert s[0]["from_folk_id"] == "b"
    assert s[0]["to_folk_id"] == "a"
    assert s[0]["amount"] == Decimal("30.00")


def test_payments_must_equal_expense():
    assert business.payments_equal_expense_amount(
        {"a": Decimal("40"), "b": Decimal("60")},
        Decimal("100"),
    )
    assert not business.payments_equal_expense_amount(
        {"a": Decimal("40"), "b": Decimal("59")},
        Decimal("100"),
    )
