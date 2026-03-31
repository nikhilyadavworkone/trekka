"""Build template-friendly rows for balances and settlements (no DB)."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from expenses.services import business


def folk_names_by_id(folks: list[dict[str, Any]]) -> dict[str, str]:
    return {f["folk_id"]: f["name"] for f in folks}


def balance_display_rows(
    expense_rows: list[dict[str, Any]],
    name_by_id: dict[str, str],
) -> list[dict[str, Any]]:
    """
    Each row: folk_id, name, net (Decimal), css_class (positive|negative|zero), subtitle.
    Sorted by name. Omits folk with zero net unless include_zero (we include for clarity).
    """
    snaps = business.expense_snapshots_from_records(expense_rows)
    balances = business.calculate_net_balances(snaps)
    rows: list[dict[str, Any]] = []
    for fid, b in sorted(balances.items(), key=lambda x: name_by_id.get(x[0], x[0]).lower()):
        net: Decimal = b["net_balance"]
        if net > Decimal("0.005"):
            css = "balance-positive"
            subtitle = "should receive"
        elif net < Decimal("-0.005"):
            css = "balance-negative"
            subtitle = "owes"
        else:
            css = "balance-zero"
            subtitle = "settled"
        rows.append(
            {
                "folk_id": fid,
                "name": name_by_id.get(fid, fid),
                "net": net,
                "abs_display": abs(net),
                "css_class": css,
                "subtitle": subtitle,
            }
        )
    return rows


def settlement_display_rows(
    expense_rows: list[dict[str, Any]],
    name_by_id: dict[str, str],
) -> list[dict[str, Any]]:
    snaps = business.expense_snapshots_from_records(expense_rows)
    balances = business.calculate_net_balances(snaps)
    net_only = {fid: b["net_balance"] for fid, b in balances.items()}
    raw = business.generate_settlements(net_only)
    out: list[dict[str, Any]] = []
    for s in raw:
        out.append(
            {
                "from_name": name_by_id.get(s["from_folk_id"], s["from_folk_id"]),
                "to_name": name_by_id.get(s["to_folk_id"], s["to_folk_id"]),
                "amount": s["amount"],
            }
        )
    return out


def expense_share_rows(
    amount: Decimal,
    participants: dict[str, Decimal],
    name_by_id: dict[str, str],
) -> list[dict[str, Any]]:
    """Per-participant owed share for expense detail."""
    owed = business.calculate_owed_per_participant(amount, participants)
    rows = []
    for fid, share in sorted(owed.items(), key=lambda x: name_by_id.get(x[0], x[0]).lower()):
        rows.append(
            {
                "folk_id": fid,
                "name": name_by_id.get(fid, fid),
                "share": share,
            }
        )
    return rows


def payer_display_rows(
    payers: dict[str, Decimal],
    name_by_id: dict[str, str],
) -> list[dict[str, Any]]:
    rows = []
    for fid, amt in sorted(payers.items(), key=lambda x: name_by_id.get(x[0], x[0]).lower()):
        rows.append(
            {
                "folk_id": fid,
                "name": name_by_id.get(fid, fid),
                "amount": amt,
            }
        )
    return rows
