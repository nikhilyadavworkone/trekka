from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from rest_framework import serializers


class FolkSerializer(serializers.Serializer):
    folk_id = serializers.CharField(max_length=128)
    name = serializers.CharField(max_length=512)


class FolkCreateSerializer(serializers.Serializer):
    folk_id = serializers.CharField(max_length=128, required=False, allow_blank=False)
    name = serializers.CharField(max_length=512)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if not attrs.get("folk_id"):
            attrs["folk_id"] = str(uuid.uuid4())
        return attrs


class EventSerializer(serializers.Serializer):
    event_id = serializers.CharField(max_length=128)
    name = serializers.CharField(max_length=512)
    date = serializers.DateField()


class EventCreateSerializer(serializers.Serializer):
    event_id = serializers.CharField(max_length=128, required=False)
    name = serializers.CharField(max_length=512)
    date = serializers.DateField()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if not attrs.get("event_id"):
            attrs["event_id"] = str(uuid.uuid4())
        return attrs


class PayerItemSerializer(serializers.Serializer):
    folk_id = serializers.CharField(max_length=128)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.01"))


class ParticipantWeightedSerializer(serializers.Serializer):
    folk_id = serializers.CharField(max_length=128)
    weight = serializers.DecimalField(max_digits=14, decimal_places=4, min_value=Decimal("0.0001"))


class ExpenseCreateSerializer(serializers.Serializer):
    expense_id = serializers.CharField(max_length=128, required=False)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.01"))
    payers = PayerItemSerializer(many=True)
    equal_split = serializers.BooleanField(required=False, default=False)
    participant_folk_ids = serializers.ListField(
        child=serializers.CharField(max_length=128),
        required=False,
        allow_empty=True,
    )
    participants = ParticipantWeightedSerializer(many=True, required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        equal = attrs.get("equal_split") is True
        pids = attrs.get("participant_folk_ids") or []
        weighted = attrs.get("participants") or []

        if equal:
            if not pids:
                raise serializers.ValidationError(
                    "equal_split requires non-empty participant_folk_ids"
                )
            if weighted:
                raise serializers.ValidationError(
                    "Do not send participants when equal_split is true"
                )
            attrs["participant_weights"] = {fid: Decimal("1") for fid in pids}
        else:
            if not weighted:
                raise serializers.ValidationError(
                    "Provide participants (weighted) or equal_split + participant_folk_ids"
                )
            seen: set[str] = set()
            weights: dict[str, Decimal] = {}
            for row in weighted:
                fid = row["folk_id"]
                if fid in seen:
                    raise serializers.ValidationError(f"Duplicate participant: {fid}")
                seen.add(fid)
                weights[fid] = row["weight"]
            attrs["participant_weights"] = weights

        if not attrs.get("expense_id"):
            attrs["expense_id"] = str(uuid.uuid4())

        payer_folk = [p["folk_id"] for p in attrs["payers"]]
        if len(payer_folk) != len(set(payer_folk)):
            raise serializers.ValidationError("Duplicate payer folk_id in payers")

        total_paid = sum((p["amount"] for p in attrs["payers"]), start=Decimal("0"))
        if total_paid != attrs["amount"]:
            raise serializers.ValidationError(
                {"payers": f"Sum of payer amounts ({total_paid}) must equal expense amount ({attrs['amount']})."}
            )

        return attrs


class ExpenseListItemSerializer(serializers.Serializer):
    expense_id = serializers.CharField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    participants = serializers.DictField(child=serializers.FloatField())
    payers = serializers.DictField(child=serializers.FloatField())
