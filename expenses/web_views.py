from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from django import forms
from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST
from neo4j.exceptions import AuthError, ClientError, ServiceUnavailable

from expenses.forms import (
    EventForm,
    ExpenseWebForm,
    FolkForm,
    build_payer_formset,
    clean_payers_from_formset,
    new_expense_id,
)
from expenses.neo4j_client import close_driver
from expenses.services import business, crud
from expenses.utils.display import (
    balance_display_rows,
    expense_share_rows,
    folk_names_by_id,
    payer_display_rows,
    settlement_display_rows,
)


def _neo4j_message(exc: ClientError) -> str:
    msg = getattr(exc, "message", str(exc)) or ""
    if "ConstraintValidationFailed" in msg or "constraint" in msg.lower():
        return "That record already exists or violates a uniqueness rule."
    return msg or "Database error."


def _neo4j_transport_message(request: HttpRequest, exc: Exception) -> None:
    if isinstance(exc, AuthError):
        close_driver()
        messages.error(
            request,
            "Neo4j rejected the username or password. Set NEO4J_USER and "
            "NEO4J_PASSWORD in your .env to match your database (e.g. neo4j/your-password).",
        )
    elif isinstance(exc, ServiceUnavailable):
        close_driver()
        messages.error(
            request,
            "Cannot reach Neo4j. Check NEO4J_URI and that the database is running.",
        )
    else:
        messages.error(request, str(exc) or "Neo4j error.")


def _neo4j_try(request: HttpRequest, fn, /, *, default):
    """Run a Neo4j-backed callable; on auth / network failure, notify and return default."""
    try:
        return fn()
    except (AuthError, ServiceUnavailable) as e:
        _neo4j_transport_message(request, e)
        return default


def _all_folk_name_map(request: HttpRequest) -> dict[str, str]:
    folks = _neo4j_try(request, crud.list_folks, default=[])
    return folk_names_by_id(folks)


@require_http_methods(["GET"])
def dashboard(request: HttpRequest) -> HttpResponse:
    events = _neo4j_try(request, crud.list_events, default=[])
    return render(
        request,
        "expenses/dashboard.html",
        {"events": events, "title": "Dashboard"},
    )


@require_http_methods(["GET", "HEAD"])
def event_list(request: HttpRequest) -> HttpResponse:
    events = _neo4j_try(request, crud.list_events, default=[])
    return render(request, "expenses/event_list.html", {"events": events, "title": "Events"})


@require_http_methods(["GET", "POST"])
def event_create(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = EventForm(request.POST)
        if form.is_valid():
            eid = str(uuid.uuid4())
            try:
                crud.create_event(eid, form.cleaned_data["name"], form.cleaned_data["date"])
            except (AuthError, ServiceUnavailable) as e:
                _neo4j_transport_message(request, e)
            except ClientError as e:
                messages.error(request, _neo4j_message(e))
            else:
                messages.success(request, "Event created.")
                return redirect("expenses:event_detail", event_id=eid)
    else:
        form = EventForm(initial={"date": date.today()})
    return render(
        request,
        "expenses/event_form.html",
        {"form": form, "title": "Create event", "submit_label": "Create"},
    )


@require_http_methods(["GET"])
def event_detail(request: HttpRequest, event_id: str) -> HttpResponse:
    try:
        ev = crud.get_event(event_id)
        expense_rows = crud.list_event_expense_rows(event_id)
        participants = crud.list_event_involved_folks(event_id)
    except crud.NotFound:
        messages.error(request, "Event not found.")
        return redirect("expenses:dashboard")
    except (AuthError, ServiceUnavailable) as e:
        _neo4j_transport_message(request, e)
        return redirect("expenses:dashboard")

    name_map = _all_folk_name_map(request)
    expense_table_rows = []
    for row in expense_rows:
        expense_table_rows.append(
            {
                "expense_id": row["expense_id"],
                "amount": row["amount"],
                "participant_names": [name_map.get(fid, fid) for fid in row["participants"].keys()],
                "payer_lines": payer_display_rows(
                    {k: Decimal(str(v)) for k, v in row["payers"].items()},
                    name_map,
                ),
            }
        )
    balances = balance_display_rows(expense_rows, name_map)
    settlements = settlement_display_rows(expense_rows, name_map)

    return render(
        request,
        "expenses/event_detail.html",
        {
            "event": ev,
            "participants": participants,
            "expense_rows": expense_table_rows,
            "balances": balances,
            "settlements": settlements,
            "title": ev["name"],
        },
    )


@require_http_methods(["GET", "POST"])
def event_delete(request: HttpRequest, event_id: str) -> HttpResponse:
    try:
        ev = crud.get_event(event_id)
    except crud.NotFound:
        messages.error(request, "Event not found.")
        return redirect("expenses:event_list")
    except (AuthError, ServiceUnavailable) as e:
        _neo4j_transport_message(request, e)
        return redirect("expenses:event_list")
    if request.method == "POST":
        try:
            crud.delete_event(event_id)
        except (AuthError, ServiceUnavailable) as e:
            _neo4j_transport_message(request, e)
            return redirect("expenses:event_list")
        messages.success(request, "Event deleted.")
        return redirect("expenses:event_list")
    return render(
        request,
        "expenses/event_confirm_delete.html",
        {"event": ev, "title": "Delete event"},
    )


@require_http_methods(["GET"])
def folk_list(request: HttpRequest) -> HttpResponse:
    folks = _neo4j_try(request, crud.list_folks, default=[])
    return render(request, "expenses/folk_list.html", {"folks": folks, "title": "Folks"})


@require_http_methods(["GET", "POST"])
def folk_create(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = FolkForm(request.POST)
        if form.is_valid():
            fid = str(uuid.uuid4())
            try:
                crud.create_folk(fid, form.cleaned_data["name"])
            except (AuthError, ServiceUnavailable) as e:
                _neo4j_transport_message(request, e)
            except ClientError as e:
                messages.error(request, _neo4j_message(e))
            else:
                messages.success(request, "Folk created.")
                return redirect("expenses:folk_list")
    else:
        form = FolkForm()
    return render(
        request,
        "expenses/folk_form.html",
        {"form": form, "title": "Add folk", "submit_label": "Save"},
    )


@require_http_methods(["GET", "POST"])
def folk_edit(request: HttpRequest, folk_id: str) -> HttpResponse:
    try:
        row = crud.get_folk(folk_id)
    except crud.NotFound:
        messages.error(request, "Folk not found.")
        return redirect("expenses:folk_list")
    except (AuthError, ServiceUnavailable) as e:
        _neo4j_transport_message(request, e)
        return redirect("expenses:folk_list")
    if request.method == "POST":
        form = FolkForm(request.POST)
        if form.is_valid():
            try:
                crud.update_folk(folk_id, form.cleaned_data["name"])
            except crud.NotFound:
                messages.error(request, "Folk not found.")
            except (AuthError, ServiceUnavailable) as e:
                _neo4j_transport_message(request, e)
            else:
                messages.success(request, "Saved.")
                return redirect("expenses:folk_list")
    else:
        form = FolkForm(initial={"name": row["name"]})
    return render(
        request,
        "expenses/folk_form.html",
        {"form": form, "title": "Edit folk", "submit_label": "Save", "folk": row},
    )


@require_http_methods(["GET", "POST"])
def folk_delete(request: HttpRequest, folk_id: str) -> HttpResponse:
    try:
        folk = crud.get_folk(folk_id)
    except crud.NotFound:
        messages.error(request, "Folk not found.")
        return redirect("expenses:folk_list")
    except (AuthError, ServiceUnavailable) as e:
        _neo4j_transport_message(request, e)
        return redirect("expenses:folk_list")
    if request.method == "POST":
        try:
            crud.delete_folk(folk_id)
        except crud.NotFound:
            messages.error(request, "Folk not found.")
        except crud.Conflict as e:
            messages.error(request, str(e))
        except (AuthError, ServiceUnavailable) as e:
            _neo4j_transport_message(request, e)
        else:
            messages.success(request, "Folk deleted.")
        return redirect("expenses:folk_list")
    return render(
        request,
        "expenses/folk_confirm_delete.html",
        {"folk": folk, "title": "Delete folk"},
    )


@require_http_methods(["GET", "POST"])
def expense_create(request: HttpRequest, event_id: str) -> HttpResponse:
    try:
        crud.get_event(event_id)
    except crud.NotFound:
        messages.error(request, "Event not found.")
        return redirect("expenses:dashboard")
    except (AuthError, ServiceUnavailable) as e:
        _neo4j_transport_message(request, e)
        return redirect("expenses:dashboard")

    folk_list = _neo4j_try(request, crud.list_folks, default=[])
    choices = [(f["folk_id"], f["name"]) for f in folk_list]

    if request.method == "POST":
        form = ExpenseWebForm(request.POST, participant_choices=choices)
        payer_fs = build_payer_formset(request.POST, choices)
        if form.is_valid() and payer_fs.is_valid():
            try:
                payers = clean_payers_from_formset(payer_fs)
            except forms.ValidationError as e:
                msg = e.messages[0] if getattr(e, "messages", None) else str(e)
                form.add_error(None, msg)
                payers = {}
            else:
                amount: Decimal = form.cleaned_data["amount"]
                if not business.payments_equal_expense_amount(payers, amount):
                    total_paid = sum(payers.values(), start=Decimal("0"))
                    form.add_error(
                        None,
                        f"Sum of payer amounts ({total_paid}) must equal expense amount ({amount}).",
                    )
                else:
                    parts = {k: v for k, v in form.cleaned_data["participant_weights"].items()}
                    eid = new_expense_id()
                    try:
                        crud.create_expense(
                            event_id=event_id,
                            expense_id=eid,
                            amount=amount,
                            participants=parts,
                            payers=payers,
                        )
                    except ValueError as e:
                        form.add_error(None, str(e))
                    except crud.NotFound as e:
                        form.add_error(None, str(e))
                    except (AuthError, ServiceUnavailable) as e:
                        _neo4j_transport_message(request, e)
                    except ClientError as e:
                        messages.error(request, _neo4j_message(e))
                    else:
                        messages.success(request, "Expense added.")
                        return redirect("expenses:event_detail", event_id=event_id)
    else:
        form = ExpenseWebForm(participant_choices=choices)
        payer_fs = build_payer_formset(None, choices)

    return render(
        request,
        "expenses/expense_form.html",
        {
            "form": form,
            "payer_fs": payer_fs,
            "event_id": event_id,
            "folks": folk_list,
            "title": "Add expense",
        },
    )


@require_http_methods(["GET"])
def expense_detail(request: HttpRequest, event_id: str, expense_id: str) -> HttpResponse:
    try:
        crud.get_event(event_id)
        row = crud.get_event_expense_row(event_id, expense_id)
    except crud.NotFound:
        messages.error(request, "Expense not found.")
        return redirect("expenses:event_detail", event_id=event_id)
    except (AuthError, ServiceUnavailable) as e:
        _neo4j_transport_message(request, e)
        return redirect("expenses:dashboard")

    name_map = _all_folk_name_map(request)
    amount = Decimal(str(row["amount"]))
    participants_dec = {k: Decimal(str(v)) for k, v in row["participants"].items()}
    payers_dec = {k: Decimal(str(v)) for k, v in row["payers"].items()}

    return render(
        request,
        "expenses/expense_detail.html",
        {
            "event_id": event_id,
            "expense_id": expense_id,
            "amount": amount,
            "payer_rows": payer_display_rows(payers_dec, name_map),
            "share_rows": expense_share_rows(amount, participants_dec, name_map),
            "title": f"Expense {expense_id[:8]}…",
        },
    )


@require_POST
def expense_delete(request: HttpRequest, event_id: str, expense_id: str) -> HttpResponse:
    try:
        crud.delete_expense(event_id, expense_id)
    except crud.NotFound:
        messages.error(request, "Expense not found.")
    except (AuthError, ServiceUnavailable) as e:
        _neo4j_transport_message(request, e)
    else:
        messages.success(request, "Expense deleted.")
    return redirect("expenses:event_detail", event_id=event_id)
