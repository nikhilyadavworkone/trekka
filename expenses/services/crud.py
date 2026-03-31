"""Neo4j CRUD for Folk, Event, Expense. Thin; validation in serializers / views."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from neo4j.exceptions import Neo4jError

from expenses.neo4j_client import session
from expenses.services import business


class Neo4jErrorApp(Exception):
    pass


class NotFound(Neo4jErrorApp):
    pass


class Conflict(Neo4jErrorApp):
    pass


def _run(cypher: str, **params: Any) -> list[dict[str, Any]]:
    with session() as sess:
        result = sess.run(cypher, **params)
        return [r.data() for r in result]


def _write(cypher: str, **params: Any) -> list[dict[str, Any]]:
    with session() as sess:
        result = sess.run(cypher, **params)
        return [r.data() for r in result]


# --- Folk ---

def create_folk(folk_id: str, name: str) -> dict[str, Any]:
    rows = _write(
        """
        CREATE (f:Folk {folk_id: $folk_id, name: $name})
        RETURN f.folk_id AS folk_id, f.name AS name
        """,
        folk_id=folk_id,
        name=name,
    )
    return rows[0]


def get_folk(folk_id: str) -> dict[str, Any]:
    rows = _run(
        "MATCH (f:Folk {folk_id: $folk_id}) RETURN f.folk_id AS folk_id, f.name AS name",
        folk_id=folk_id,
    )
    if not rows:
        raise NotFound(f"Folk {folk_id} not found")
    return rows[0]


def list_folks() -> list[dict[str, Any]]:
    return _run(
        "MATCH (f:Folk) RETURN f.folk_id AS folk_id, f.name AS name ORDER BY f.name"
    )


def update_folk(folk_id: str, name: str) -> dict[str, Any]:
    rows = _write(
        """
        MATCH (f:Folk {folk_id: $folk_id})
        SET f.name = $name
        RETURN f.folk_id AS folk_id, f.name AS name
        """,
        folk_id=folk_id,
        name=name,
    )
    if not rows:
        raise NotFound(f"Folk {folk_id} not found")
    return rows[0]


def delete_folk(folk_id: str) -> None:
    rows = _write(
        """
        MATCH (f:Folk {folk_id: $folk_id})
        OPTIONAL MATCH (f)-[r]-()
        WITH f, count(r) AS rels
        WHERE rels = 0
        DELETE f
        RETURN count(f) AS deleted
        """,
        folk_id=folk_id,
    )
    if not rows or rows[0].get("deleted", 0) == 0:
        raise Conflict("Folk has relationships or does not exist; cannot delete")


# --- Event ---

def create_event(event_id: str, name: str, event_date: date) -> dict[str, Any]:
    rows = _write(
        """
        CREATE (e:Event {event_id: $event_id, name: $name, date: date($date_str)})
        RETURN e.event_id AS event_id, e.name AS name, toString(e.date) AS date
        """,
        event_id=event_id,
        name=name,
        date_str=event_date.isoformat(),
    )
    return rows[0]


def get_event(event_id: str) -> dict[str, Any]:
    rows = _run(
        """
        MATCH (e:Event {event_id: $event_id})
        RETURN e.event_id AS event_id, e.name AS name, toString(e.date) AS date
        """,
        event_id=event_id,
    )
    if not rows:
        raise NotFound(f"Event {event_id} not found")
    return rows[0]


def list_events() -> list[dict[str, Any]]:
    return _run(
        """
        MATCH (e:Event)
        RETURN e.event_id AS event_id, e.name AS name, toString(e.date) AS date
        ORDER BY e.date DESC
        """
    )


def update_event(event_id: str, name: str | None, event_date: date | None) -> dict[str, Any]:
    sets = []
    params: dict[str, Any] = {"event_id": event_id}
    if name is not None:
        sets.append("e.name = $name")
        params["name"] = name
    if event_date is not None:
        sets.append("e.date = date($date_str)")
        params["date_str"] = event_date.isoformat()
    if not sets:
        return get_event(event_id)
    cypher = f"""
        MATCH (e:Event {{event_id: $event_id}})
        SET {", ".join(sets)}
        RETURN e.event_id AS event_id, e.name AS name, toString(e.date) AS date
    """
    rows = _write(cypher, **params)
    if not rows:
        raise NotFound(f"Event {event_id} not found")
    return rows[0]


def delete_event(event_id: str) -> None:
    get_event(event_id)
    _write(
        """
        MATCH (ev:Event {event_id: $event_id})
        OPTIONAL MATCH (ev)-[:HAS_EXPENSE]->(ex:Expense)
        DETACH DELETE ex
        WITH DISTINCT ev
        DETACH DELETE ev
        """,
        event_id=event_id,
    )


def _normalize_expense_row(r: dict[str, Any]) -> dict[str, Any]:
    participants: dict[str, float] = {}
    for p in r["parts"]:
        if p.get("fid") is not None:
            participants[p["fid"]] = float(p["w"])
    payers: dict[str, float] = {}
    for p in r["pays"]:
        if p.get("fid") is not None:
            payers[p["fid"]] = float(p["a"])
    return {
        "expense_id": r["expense_id"],
        "amount": r["amount"],
        "participants": participants,
        "payers": payers,
    }


def list_event_expense_rows(event_id: str) -> list[dict[str, Any]]:
    """Rows suitable for business.expense_snapshots_from_records."""
    rows = _run(
        """
        MATCH (ev:Event {event_id: $event_id})-[:HAS_EXPENSE]->(e:Expense)
        OPTIONAL MATCH (e)-[ha:HAS_ACTOR]->(pf:Folk)
        OPTIONAL MATCH (payer:Folk)-[pd:PAID]->(e)
        WITH e, collect(DISTINCT {fid: pf.folk_id, w: ha.weight}) AS parts,
             collect(DISTINCT {fid: payer.folk_id, a: pd.amount}) AS pays
        RETURN e.expense_id AS expense_id, e.amount AS amount, parts, pays
        """,
        event_id=event_id,
    )
    return [_normalize_expense_row(r) for r in rows]


def get_event_expense_row(event_id: str, expense_id: str) -> dict[str, Any]:
    """Single expense row in the same shape as list_event_expense_rows items."""
    rows = _run(
        """
        MATCH (ev:Event {event_id: $event_id})-[:HAS_EXPENSE]->(e:Expense {expense_id: $expense_id})
        OPTIONAL MATCH (e)-[ha:HAS_ACTOR]->(pf:Folk)
        OPTIONAL MATCH (payer:Folk)-[pd:PAID]->(e)
        WITH e, collect(DISTINCT {fid: pf.folk_id, w: ha.weight}) AS parts,
             collect(DISTINCT {fid: payer.folk_id, a: pd.amount}) AS pays
        RETURN e.expense_id AS expense_id, e.amount AS amount, parts, pays
        """,
        event_id=event_id,
        expense_id=expense_id,
    )
    if not rows:
        raise NotFound("Expense not found for this event")
    return _normalize_expense_row(rows[0])


def list_event_involved_folks(event_id: str) -> list[dict[str, Any]]:
    """
    Distinct folks who appear as participants or payers on any expense in the event.
    Sorted by name. Empty list if no expenses.
    """
    rows = list_event_expense_rows(event_id)
    ids: set[str] = set()
    for r in rows:
        ids.update(r["participants"].keys())
        ids.update(r["payers"].keys())
    if not ids:
        return []
    out: list[dict[str, Any]] = []
    for fid in ids:
        try:
            out.append(get_folk(fid))
        except NotFound:
            out.append({"folk_id": fid, "name": fid})
    out.sort(key=lambda x: (x["name"] or "").lower())
    return out


def assert_folks_exist(folk_ids: set[str]) -> None:
    if not folk_ids:
        return
    rows = _run(
        """
        UNWIND $ids AS fid
        OPTIONAL MATCH (f:Folk {folk_id: fid})
        WITH fid, f
        WHERE f IS NULL
        WITH collect(fid) AS missing
        RETURN missing
        """,
        ids=list(folk_ids),
    )
    missing: list = []
    if rows and rows[0].get("missing") is not None:
        missing = list(rows[0]["missing"])
    if missing:
        raise NotFound(f"Unknown folk_id(s): {sorted(set(missing))}")


def create_expense(
    event_id: str,
    expense_id: str,
    amount: Decimal,
    participants: dict[str, Decimal],
    payers: dict[str, Decimal],
) -> dict[str, Any]:
    if not participants:
        raise ValueError("at least one participant required")
    if not business.payments_equal_expense_amount(payers, amount):
        raise ValueError("sum of payments must equal expense amount")
    try:
        business.calculate_owed_per_participant(amount, participants)
    except ValueError as e:
        raise ValueError(str(e)) from e

    all_folks = set(participants) | set(payers)
    assert_folks_exist(all_folks)
    get_event(event_id)

    part_list = [{"fid": fid, "w": float(w)} for fid, w in participants.items()]
    pay_list = [{"fid": fid, "a": float(a)} for fid, a in payers.items()]

    _write(
        """
        MATCH (ev:Event {event_id: $event_id})
        CREATE (e:Expense {expense_id: $expense_id, amount: $amount})
        CREATE (ev)-[:HAS_EXPENSE]->(e)
        WITH e
        UNWIND $parts AS p
        MATCH (f:Folk {folk_id: p.fid})
        CREATE (e)-[:HAS_ACTOR {weight: p.w}]->(f)
        WITH DISTINCT e
        UNWIND $pays AS py
        MATCH (pf:Folk {folk_id: py.fid})
        CREATE (pf)-[:PAID {amount: py.a}]->(e)
        RETURN e.expense_id AS expense_id, e.amount AS amount
        """,
        event_id=event_id,
        expense_id=expense_id,
        amount=float(amount),
        parts=part_list,
        pays=pay_list,
    )
    return {"expense_id": expense_id, "amount": str(amount), "event_id": event_id}


def delete_expense(event_id: str, expense_id: str) -> None:
    rows = _write(
        """
        MATCH (ev:Event {event_id: $event_id})-[:HAS_EXPENSE]->(e:Expense {expense_id: $expense_id})
        DETACH DELETE e
        RETURN count(e) AS deleted
        """,
        event_id=event_id,
        expense_id=expense_id,
    )
    if not rows or rows[0].get("deleted", 0) == 0:
        raise NotFound("Expense not found for this event")


def ping() -> bool:
    try:
        _run("RETURN 1 AS ok")
        return True
    except Neo4jError:
        return False
