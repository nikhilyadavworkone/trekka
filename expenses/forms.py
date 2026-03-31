from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from django import forms
from django.forms import BaseFormSet, formset_factory


class FolkForm(forms.Form):
    name = forms.CharField(max_length=512, widget=forms.TextInput(attrs={"class": "input"}))


class EventForm(forms.Form):
    name = forms.CharField(max_length=512, widget=forms.TextInput(attrs={"class": "input"}))
    date = forms.DateField(widget=forms.DateInput(attrs={"type": "date", "class": "input"}))


class PayerLineForm(forms.Form):
    folk_id = forms.ChoiceField(
        required=False,
        choices=[("", "— Select —")],
        widget=forms.Select(attrs={"class": "input payer-folk"}),
    )
    amount = forms.DecimalField(
        required=False,
        min_value=Decimal("0.01"),
        max_digits=14,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "input payer-amt", "step": "0.01", "min": "0.01"}),
    )

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean()
        fid = (cleaned.get("folk_id") or "").strip()
        amt = cleaned.get("amount")
        if not fid and amt is None:
            return cleaned
        if not fid:
            raise forms.ValidationError("Select a person for each payer row that has an amount.")
        if amt is None:
            raise forms.ValidationError("Enter an amount for each selected payer.")
        return cleaned


class BasePayerLineFormSet(BaseFormSet):
    def __init__(
        self,
        data: Any = None,
        files: Any = None,
        prefix: str | None = None,
        initial: Any = None,
        folk_choices: list[tuple[str, str]] | None = None,
        **kwargs: Any,
    ) -> None:
        self.folk_choices = list(folk_choices or [])
        super().__init__(data, files, prefix=prefix, initial=initial, **kwargs)

    def _construct_form(self, i: int, **kwargs: Any) -> forms.Form:
        form = super()._construct_form(i, **kwargs)
        form.fields["folk_id"].choices = [("", "— Select —")] + self.folk_choices
        return form


PayerLineFormSet = formset_factory(
    PayerLineForm,
    formset=BasePayerLineFormSet,
    extra=2,
    min_num=0,
    max_num=30,
    can_delete=False,
)


class ExpenseWebForm(forms.Form):
    amount = forms.DecimalField(
        min_value=Decimal("0.01"),
        max_digits=14,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "input", "step": "0.01", "min": "0.01"}),
    )
    split_type = forms.ChoiceField(
        choices=[("equal", "Equal"), ("custom", "Custom")],
        widget=forms.RadioSelect(attrs={"class": "radio"}),
    )
    participants = forms.MultipleChoiceField(
        choices=[],
        widget=forms.CheckboxSelectMultiple(attrs={"class": "checkbox"}),
        error_messages={"required": "Select at least one participant."},
    )

    def __init__(self, *args: Any, participant_choices: list[tuple[str, str]], **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["participants"].choices = participant_choices

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean()
        if not cleaned:
            return cleaned
        split = cleaned.get("split_type")
        p_ids = cleaned.get("participants") or []
        if not p_ids:
            raise forms.ValidationError("Select at least one participant.")
        weights: dict[str, Decimal] = {}
        if split == "equal":
            weights = {fid: Decimal("1") for fid in p_ids}
        else:
            for fid in p_ids:
                key = f"weight_{fid}"
                raw = self.data.get(key)
                if raw is None or str(raw).strip() == "":
                    raise forms.ValidationError(f"Weight required for each participant (missing for {fid}).")
                try:
                    w = Decimal(str(raw))
                except Exception as e:
                    raise forms.ValidationError(f"Invalid weight for participant.") from e
                if w <= 0:
                    raise forms.ValidationError("Each weight must be positive.")
                weights[fid] = w
        cleaned["participant_weights"] = weights
        return cleaned


def build_payer_formset(
    data: Any,
    folk_choices: list[tuple[str, str]],
    prefix: str = "pay",
) -> Any:
    return PayerLineFormSet(data, prefix=prefix, folk_choices=folk_choices)


def clean_payers_from_formset(formset: Any) -> dict[str, Decimal]:
    payers: dict[str, Decimal] = {}
    for form in formset.forms:
        if not form.cleaned_data:
            continue
        fid = form.cleaned_data.get("folk_id")
        amt = form.cleaned_data.get("amount")
        if not fid or amt is None:
            continue
        if fid in payers:
            raise forms.ValidationError("Each payer can only appear once.")
        payers[fid] = amt
    if not payers:
        raise forms.ValidationError("Add at least one payer with an amount.")
    return payers


def new_expense_id() -> str:
    return str(uuid.uuid4())
