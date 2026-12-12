from decimal import Decimal

from django.db import transaction
from rest_framework import serializers

from apps.audit.services import log_action
from apps.core.fields import OrgScopedPrimaryKeyField
from apps.core.money import money
from apps.invoices.models import Invoice

from .models import CreditNote


class CreditNoteSerializer(serializers.ModelSerializer):
    invoice = OrgScopedPrimaryKeyField(queryset=Invoice.objects.all())
    invoice_number = serializers.CharField(source="invoice.number", read_only=True)
    customer_name = serializers.CharField(source="invoice.bill_to_name", read_only=True)

    class Meta:
        model = CreditNote
        fields = [
            "id", "number", "invoice", "invoice_number", "customer_name",
            "status", "credit_date", "reason", "amount", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "number", "invoice_number", "customer_name", "status", "created_at", "updated_at"]

    def validate_reason(self, value):
        value = (value or "").strip()
        if len(value) < 3:
            raise serializers.ValidationError("Provide a clear reason for the credit note.")
        return value

    def validate_amount(self, value):
        amt = money(value)
        if amt <= Decimal("0.00"):
            raise serializers.ValidationError("Credit amount must be greater than zero.")
        return amt

    @transaction.atomic
    def create(self, validated_data):
        request = self.context["request"]
        org = request.user.organization
        inv = Invoice.objects.select_for_update().get(pk=validated_data["invoice"].pk, organization=org)
        if inv.status == Invoice.Status.DRAFT or inv.status == Invoice.Status.CANCELLED:
            raise serializers.ValidationError({"invoice": ["Credit notes can only be issued for finalized or sent invoices."]})

        amt = money(validated_data["amount"])
        existing_credits = money(
            sum((money(cn.amount) for cn in inv.credit_notes.filter(status=CreditNote.Status.ISSUED)), Decimal("0.00"))
        )
        max_creditable = money(inv.grand_total - existing_credits)
        if amt > max_creditable:
            raise serializers.ValidationError(
                {"amount": [f"Credit amount (₹{amt}) exceeds remaining creditable balance (₹{max_creditable})."]}
            )

        seq_num = CreditNote.objects.filter(organization=org).count() + 1
        number = f"CN-{seq_num:04d}"
        cn = CreditNote.objects.create(
            organization=org,
            invoice=inv,
            number=number,
            credit_date=validated_data["credit_date"],
            reason=validated_data["reason"],
            amount=amt,
            created_by=request.user,
        )
        log_action(
            request,
            "credit_note.issued",
            cn,
            summary=f"{cn.number} for {inv.number or inv.pk}",
            changes={"amount": str(cn.amount), "invoice_id": inv.pk},
        )
        return cn