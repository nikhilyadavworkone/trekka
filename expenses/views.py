from __future__ import annotations

from decimal import Decimal

from neo4j.exceptions import ClientError
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from expenses.serializers import (
    EventCreateSerializer,
    ExpenseCreateSerializer,
    FolkCreateSerializer,
)
from expenses.services import business, crud


def _client_error_response(exc: ClientError) -> Response | None:
    msg = getattr(exc, "message", str(exc)) or ""
    code = getattr(exc, "code", "") or ""
    if "ConstraintValidationFailed" in msg or "constraint" in msg.lower():
        return Response({"detail": "Unique constraint violation", "error": msg}, status=409)
    if "Neo.ClientError" in code and "Constraint" in msg:
        return Response({"detail": "Unique constraint violation", "error": msg}, status=409)
    return None


@api_view(["GET", "POST"])
def folks(request: Request) -> Response:
    if request.method == "GET":
        data = crud.list_folks()
        return Response(data)
    ser = FolkCreateSerializer(data=request.data)
    if not ser.is_valid():
        return Response(ser.errors, status=400)
    v = ser.validated_data
    try:
        row = crud.create_folk(v["folk_id"], v["name"])
        return Response(row, status=201)
    except ClientError as e:
        r = _client_error_response(e)
        if r:
            return r
        raise


@api_view(["GET", "PATCH", "DELETE"])
def folk_detail(request: Request, folk_id: str) -> Response:
    try:
        if request.method == "GET":
            return Response(crud.get_folk(folk_id))
        if request.method == "PATCH":
            name = request.data.get("name")
            if not name:
                return Response({"detail": "name required"}, status=400)
            return Response(crud.update_folk(folk_id, name))
        crud.delete_folk(folk_id)
        return Response(status=204)
    except crud.NotFound as e:
        return Response({"detail": str(e)}, status=404)
    except crud.Conflict as e:
        return Response({"detail": str(e)}, status=409)


@api_view(["GET", "POST"])
def events(request: Request) -> Response:
    if request.method == "GET":
        return Response(crud.list_events())
    ser = EventCreateSerializer(data=request.data)
    if not ser.is_valid():
        return Response(ser.errors, status=400)
    v = ser.validated_data
    try:
        row = crud.create_event(v["event_id"], v["name"], v["date"])
        return Response(row, status=201)
    except ClientError as e:
        r = _client_error_response(e)
        if r:
            return r
        raise


@api_view(["GET", "PATCH", "DELETE"])
def event_detail(request: Request, event_id: str) -> Response:
    try:
        if request.method == "GET":
            return Response(crud.get_event(event_id))
        if request.method == "PATCH":
            from datetime import date as date_cls

            name = request.data["name"] if "name" in request.data else None
            ev_date = None
            if "date" in request.data and request.data["date"] is not None:
                ev_date = date_cls.fromisoformat(str(request.data["date"]))
            return Response(crud.update_event(event_id, name=name, event_date=ev_date))
        crud.delete_event(event_id)
        return Response(status=204)
    except crud.NotFound as e:
        return Response({"detail": str(e)}, status=404)


@api_view(["GET", "POST"])
def event_expenses(request: Request, event_id: str) -> Response:
    try:
        crud.get_event(event_id)
    except crud.NotFound as e:
        return Response({"detail": str(e)}, status=404)

    if request.method == "GET":
        rows = crud.list_event_expense_rows(event_id)
        return Response(rows)

    ser = ExpenseCreateSerializer(data=request.data)
    if not ser.is_valid():
        return Response(ser.errors, status=400)
    v = ser.validated_data
    payers = {p["folk_id"]: p["amount"] for p in v["payers"]}
    parts = {k: Decimal(str(w)) for k, w in v["participant_weights"].items()}
    try:
        out = crud.create_expense(
            event_id=event_id,
            expense_id=v["expense_id"],
            amount=v["amount"],
            participants=parts,
            payers=payers,
        )
        return Response(out, status=201)
    except ValueError as e:
        return Response({"detail": str(e)}, status=400)
    except crud.NotFound as e:
        return Response({"detail": str(e)}, status=404)
    except ClientError as e:
        r = _client_error_response(e)
        if r:
            return r
        raise


@api_view(["GET"])
def event_balances(request: Request, event_id: str) -> Response:
    try:
        crud.get_event(event_id)
    except crud.NotFound as e:
        return Response({"detail": str(e)}, status=404)
    rows = crud.list_event_expense_rows(event_id)
    snaps = business.expense_snapshots_from_records(rows)
    balances = business.calculate_net_balances(snaps)
    # JSON-serialize decimals
    out = {
        fid: {
            "total_paid": str(b["total_paid"]),
            "total_owed": str(b["total_owed"]),
            "net_balance": str(b["net_balance"]),
        }
        for fid, b in balances.items()
    }
    return Response(out)


@api_view(["GET"])
def event_settlements(request: Request, event_id: str) -> Response:
    try:
        crud.get_event(event_id)
    except crud.NotFound as e:
        return Response({"detail": str(e)}, status=404)
    rows = crud.list_event_expense_rows(event_id)
    snaps = business.expense_snapshots_from_records(rows)
    balances = business.calculate_net_balances(snaps)
    net_only = {fid: b["net_balance"] for fid, b in balances.items()}
    settlements = business.generate_settlements(net_only)
    for s in settlements:
        s["amount"] = str(s["amount"])
    return Response(settlements)


@api_view(["DELETE"])
def event_expense_detail(request: Request, event_id: str, expense_id: str) -> Response:
    try:
        crud.delete_expense(event_id, expense_id)
        return Response(status=204)
    except crud.NotFound as e:
        return Response({"detail": str(e)}, status=404)


@api_view(["GET"])
def health(request: Request) -> Response:
    ok = crud.ping()
    return Response({"neo4j": "ok" if ok else "unreachable"}, status=200 if ok else 503)
