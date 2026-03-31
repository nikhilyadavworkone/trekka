"""
Pure expense math: owed shares, net balances, greedy settlements.
No database access. Deterministic; round only where noted.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any


MONEY_QUANT = Decimal("0.01")


@dataclass(frozen=True)
class ExpenseSnapshot:
    """In-memory expense for balance math."""

    expense_id: str
    amount: Decimal
    participants: dict[str, Decimal]  # folk_id -> weight (> 0)
    payers: dict[str, Decimal]  # folk_id -> paid amount


def _d(x: Any) -> Decimal:
    if isinstance(x, Decimal):
        return x
    return Decimal(str(x))


def calculate_owed_per_participant(
    expense_amount: Decimal,
    participants: dict[str, Decimal],
) -> dict[str, Decimal]:
    """
    owed_i = (weight_i / sum(weights)) * expense_amount
    """
    if not participants:
        raise ValueError("participants must be non-empty")
    total_w = sum(participants.values(), start=Decimal("0"))
    if total_w <= 0:
        raise ValueError("total weight must be positive")
    out: dict[str, Decimal] = {}
    for fid, w in participants.items():
        if w <= 0:
            raise ValueError("each weight must be positive")
        share = (w / total_w) * expense_amount
        out[fid] = share.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
    # Fix penny drift: adjust largest weight holder
    drift = expense_amount - sum(out.values(), start=Decimal("0"))
    if drift != 0 and out:
        max_fid = max(out.keys(), key=lambda k: participants[k])
        out[max_fid] = (out[max_fid] + drift).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
    return out


def calculate_net_balances(expenses: list[ExpenseSnapshot]) -> dict[str, dict[str, Decimal]]:
    """
    Returns folk_id -> {total_paid, total_owed, net_balance}.
    Payers need not be participants; participants need not pay.
    """
    paid: dict[str, Decimal] = {}
    owed: dict[str, Decimal] = {}

    for exp in expenses:
        owed_i = calculate_owed_per_participant(exp.amount, exp.participants)
        for fid, amt in owed_i.items():
            owed[fid] = owed.get(fid, Decimal("0")) + amt
        for fid, amt in exp.payers.items():
            paid[fid] = paid.get(fid, Decimal("0")) + amt

    all_ids = set(paid) | set(owed)
    result: dict[str, dict[str, Decimal]] = {}
    for fid in all_ids:
        tp = paid.get(fid, Decimal("0"))
        to = owed.get(fid, Decimal("0"))
        net = (tp - to).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
        result[fid] = {
            "total_paid": tp.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
            "total_owed": to.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
            "net_balance": net,
        }
    return result


def generate_settlements(
    net_by_folk: dict[str, Decimal],
) -> list[dict[str, Any]]:
    """
    Greedy: debtors pay creditors. Returns list of
    {from_folk_id, to_folk_id, amount} meaning from pays to.
    Amounts rounded to cents at each edge.
    """
    eps = Decimal("0.005")
    creditors = [(fid, net_by_folk[fid]) for fid in net_by_folk if net_by_folk[fid] > eps]
    debtors = [(fid, net_by_folk[fid]) for fid in net_by_folk if net_by_folk[fid] < -eps]
    creditors.sort(key=lambda x: -x[1])
    debtors.sort(key=lambda x: x[1])

    settlements: list[dict[str, Any]] = []
    i, j = 0, 0
    while i < len(creditors) and j < len(debtors):
        cfid, cremain = creditors[i]
        dfid, dremain = debtors[j]
        pay_amt = min(cremain, abs(dremain))
        pay_amt = pay_amt.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
        if pay_amt <= eps:
            if cremain <= eps:
                i += 1
            if abs(dremain) <= eps:
                j += 1
            continue
        settlements.append(
            {
                "from_folk_id": dfid,
                "to_folk_id": cfid,
                "amount": pay_amt,
            }
        )
        creditors[i] = (cfid, (cremain - pay_amt).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP))
        debtors[j] = (dfid, (dremain + pay_amt).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP))
        if creditors[i][1] <= eps:
            i += 1
        if debtors[j][1] >= -eps:
            j += 1

    return settlements


def payments_equal_expense_amount(payers: dict[str, Decimal], expense_amount: Decimal) -> bool:
    s = sum(payers.values(), start=Decimal("0"))
    return abs(s - expense_amount) <= Decimal("0.01")


def expense_snapshots_from_records(rows: list[dict[str, Any]]) -> list[ExpenseSnapshot]:
    """Map Neo4j-style dict rows into ExpenseSnapshot list."""
    out: list[ExpenseSnapshot] = []
    for r in rows:
        out.append(
            ExpenseSnapshot(
                expense_id=r["expense_id"],
                amount=_d(r["amount"]),
                participants={k: _d(v) for k, v in r["participants"].items()},
                payers={k: _d(v) for k, v in r["payers"].items()},
            )
        )
    return out
