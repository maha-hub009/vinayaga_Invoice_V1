from decimal import Decimal, InvalidOperation

from rest_framework import serializers

from apps.core.fields import OrgScopedPrimaryKeyField
from apps.core.money import money
from apps.invoices.models import Invoice

from .models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    invoice = OrgScopedPrimaryKeyField(queryset=Invoice.objects.all())
    invoice_number = serializers.CharField(source="invoice.number", read_only=True)
    customer_name = serializers.CharField(source="invoice.bill_to_name", read_only=True)
    invoice_grand_total = serializers.DecimalField(
        source="invoice.grand_total", max_digits=14, decimal_places=2, read_only=True
    )
    invoice_balance_due = serializers.SerializerMethodField()
    method_display = serializers.CharField(source="get_method_display", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "invoice",
            "invoice_number",
            "customer_name",
            "invoice_grand_total",
            "invoice_balance_due",
            "receipt_number",
            "payment_date",
            "amount",
            "method",
            "method_display",
            "reference_number",
            "notes",
            "is_void",
            "void_reason",
            "voided_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "invoice_number",
            "customer_name",
            "invoice_grand_total",
            "invoice_balance_due",
            "receipt_number",
            "method_display",
            "is_void",
            "void_reason",
            "voided_at",
            "created_at",
            "updated_at",
        ]

    def get_invoice_balance_due(self, obj):
        return str(money(obj.invoice.grand_total - obj.invoice.amount_paid))

    def validate_amount(self, value):
        try:
            amt = money(value)
        except (ValueError, InvalidOperation):
            raise serializers.ValidationError("Enter a valid payment amount.")
        if amt <= Decimal("0.00"):
            raise serializers.ValidationError("Payment amount must be greater than zero.")
        return amt

    def validate(self, attrs):
        if self.instance is not None and self.instance.is_void:
            raise serializers.ValidationError({"detail": "Voided payments cannot be updated."})
        return attrs    