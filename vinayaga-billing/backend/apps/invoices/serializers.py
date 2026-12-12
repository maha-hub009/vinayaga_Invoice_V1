from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.catalog.models import Product
from apps.core.fields import OrgScopedPrimaryKeyField
from apps.core.gst import GST_STATES
from apps.customers.models import Customer

from . import selectors
from .models import Invoice, InvoiceItem
from .services import invoice_service
from .services.calculations import MAX_LINES


class InvoiceItemSerializer(serializers.ModelSerializer):
    product = OrgScopedPrimaryKeyField(queryset=Product.objects.all(), required=False, allow_null=True)

    class Meta:
        model = InvoiceItem
        fields = [
            "id", "product", "item_code", "description", "notes", "hsn_sac", "unit", "quantity", "unit_price",
            "discount_type", "discount_value", "gst_rate",
            "line_amount", "discount_amount", "taxable_amount", "cgst_amount", "sgst_amount",
            "igst_amount", "line_total",
        ]
        read_only_fields = [
            "id", "line_amount", "discount_amount", "taxable_amount", "cgst_amount", "sgst_amount",
            "igst_amount", "line_total",
        ]
        extra_kwargs = {"gst_rate": {"required": True}, "unit_price": {"required": True}, "quantity": {"required": True}}

    def validate_description(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Enter a description.")
        return value

    def validate_notes(self, value):
        return (value or "").strip()

    def validate(self, attrs):
        product = attrs.get("product")
        if product:  # fill blanks from the catalogue; price and GST rate are always taken as entered
            attrs.setdefault("item_code", product.item_code)
            attrs.setdefault("hsn_sac", product.hsn_sac)
            if "unit" not in attrs:
                attrs["unit"] = product.unit
        return attrs


class InvoiceSerializer(serializers.ModelSerializer):
    customer = OrgScopedPrimaryKeyField(queryset=Customer.objects.all())
    items = InvoiceItemSerializer(many=True)
    display_status = serializers.SerializerMethodField()
    balance_due = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    is_intra_state = serializers.BooleanField(read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id", "number", "status", "display_status", "customer",
            "bill_to_name", "bill_to_gstin", "bill_to_address", "bill_to_state", "ship_to_address",
            "place_of_supply", "supplier_state", "is_intra_state", "invoice_date", "due_date",
            "po_reference", "delivery_challan_reference", "notes", "terms", "items",
            "subtotal", "total_discount", "taxable_total", "cgst_total", "sgst_total", "igst_total",
            "total_tax", "round_off", "grand_total", "amount_paid", "balance_due",
            "company_snapshot", "finalized_at", "sent_at", "cancelled_at", "cancelled_reason",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "number", "status", "bill_to_name", "bill_to_gstin", "bill_to_address", "bill_to_state",
            "ship_to_address", "supplier_state", "subtotal", "total_discount", "taxable_total",
            "cgst_total", "sgst_total", "igst_total", "total_tax", "round_off", "grand_total",
            "amount_paid", "company_snapshot", "finalized_at", "sent_at", "cancelled_at",
            "cancelled_reason", "created_at", "updated_at",
        ]
        extra_kwargs = {"due_date": {"required": False}, "place_of_supply": {"required": False}}

    def get_display_status(self, obj):
        return selectors.display_status(obj, timezone.localdate())

    def validate_place_of_supply(self, value):
        if value and value not in GST_STATES.values():
            raise serializers.ValidationError("Select a valid Indian state or union territory.")
        return value

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("Add at least one line item.")
        if len(value) > MAX_LINES:
            raise serializers.ValidationError(f"An invoice can have at most {MAX_LINES} line items.")
        return value

    def validate(self, attrs):
        if self.instance is not None and self.instance.status != Invoice.Status.DRAFT:
            raise serializers.ValidationError({"detail": "Only draft invoices can be edited."})
        customer = attrs.get("customer") or (self.instance.customer if self.instance else None)
        if customer and customer.is_archived and "customer" in attrs:
            raise serializers.ValidationError({"customer": "This customer is archived."})
        invoice_date = attrs.get("invoice_date") or (self.instance.invoice_date if self.instance else None)
        due_date = attrs.get("due_date")
        if due_date and invoice_date and due_date < invoice_date:
            raise serializers.ValidationError({"due_date": "The due date cannot be before the invoice date."})
        if self.instance is None and "items" not in attrs:
            raise serializers.ValidationError({"items": "Add at least one line item."})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop("items")
        invoice = Invoice(**validated_data)
        return invoice_service.save_draft(invoice, items, is_new=True)

    @transaction.atomic
    def update(self, instance, validated_data):
        items = validated_data.pop("items", None)
        for key, value in validated_data.items():
            setattr(instance, key, value)
        if "customer" in validated_data and "place_of_supply" not in validated_data:
            instance.place_of_supply = instance.customer.state
        return invoice_service.save_draft(instance, items)


class InvoiceListSerializer(serializers.ModelSerializer):
    display_status = serializers.SerializerMethodField()
    balance_due = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id", "number", "status", "display_status", "customer", "bill_to_name", "invoice_date",
            "due_date", "grand_total", "amount_paid", "balance_due", "po_reference",
        ]

    def get_display_status(self, obj):
        return selectors.display_status(obj, timezone.localdate())


class PreviewItemSerializer(serializers.Serializer):
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3)
    unit_price = serializers.DecimalField(max_digits=14, decimal_places=2)
    gst_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    discount_type = serializers.ChoiceField(choices=["", "percent", "amount"], required=False, allow_blank=True, default="")
    discount_value = serializers.DecimalField(max_digits=14, decimal_places=2, required=False, default=0)


class InvoicePreviewSerializer(serializers.Serializer):
    place_of_supply = serializers.ChoiceField(choices=sorted(GST_STATES.values()))
    items = PreviewItemSerializer(many=True)