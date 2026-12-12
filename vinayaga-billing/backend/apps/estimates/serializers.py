from django.db import transaction
from rest_framework import serializers

from apps.catalog.models import Product
from apps.core.fields import OrgScopedPrimaryKeyField
from apps.core.gst import GST_STATES
from apps.core.money import money
from apps.customers.models import Customer
from apps.invoices.models import Invoice
from apps.invoices.services import invoice_service
from apps.invoices.services.calculations import CalculationError, MAX_LINES, calculate_invoice

from .models import Estimate, EstimateItem


class EstimateItemSerializer(serializers.ModelSerializer):
    product = OrgScopedPrimaryKeyField(queryset=Product.objects.all(), required=False, allow_null=True)

    class Meta:
        model = EstimateItem
        fields = [
            "id", "product", "item_code", "description", "notes", "hsn_sac", "unit",
            "quantity", "unit_price", "gst_rate",
            "line_amount", "taxable_amount", "cgst_amount", "sgst_amount", "igst_amount", "line_total",
        ]
        read_only_fields = [
            "id", "line_amount", "taxable_amount", "cgst_amount", "sgst_amount", "igst_amount", "line_total",
        ]
        extra_kwargs = {
            "gst_rate": {"required": True},
            "unit_price": {"required": True},
            "quantity": {"required": True},
        }

    def validate_description(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("Enter an item description.")
        return value

    def validate_notes(self, value):
        return (value or "").strip()


def _recalculate_and_save(estimate, items_data, is_new=False):
    company = estimate.organization
    customer = estimate.customer
    estimate.supplier_state = company.state
    if not estimate.place_of_supply:
        estimate.place_of_supply = customer.state
    estimate.bill_to_name = customer.name
    estimate.bill_to_gstin = customer.gstin
    estimate.bill_to_address = customer.billing_address
    estimate.bill_to_state = customer.state
    estimate.ship_to_address = customer.shipping_address
    if is_new and not estimate.terms:
        estimate.terms = company.terms_and_conditions

    lines_input = [
        {
            "quantity": it["quantity"] if isinstance(it, dict) else it.quantity,
            "unit_price": it["unit_price"] if isinstance(it, dict) else it.unit_price,
            "gst_rate": it["gst_rate"] if isinstance(it, dict) else it.gst_rate,
            "discount_type": "",
            "discount_value": 0,
        }
        for it in items_data
    ]
    try:
        calc = calculate_invoice(lines_input, estimate.is_intra_state)
    except CalculationError as exc:
        raise serializers.ValidationError({"items": [str(exc)]})

    estimate.subtotal = money(calc["subtotal"])
    estimate.taxable_total = money(calc["taxable_total"])
    estimate.cgst_total = money(calc["cgst_total"])
    estimate.sgst_total = money(calc["sgst_total"])
    estimate.igst_total = money(calc["igst_total"])
    estimate.total_tax = money(calc["total_tax"])
    estimate.round_off = money(calc["round_off"])
    estimate.grand_total = money(calc["grand_total"])
    if not estimate.number:
        count = Estimate.objects.filter(organization=company).count() + 1
        estimate.number = f"EST-{count:04d}"
    estimate.save()

    estimate.items.all().delete()
    rows = []
    for idx, (raw, line_calc) in enumerate(zip(items_data, calc["lines"]), start=1):
        d = raw if isinstance(raw, dict) else {
            "product": raw.product,
            "item_code": raw.item_code,
            "description": raw.description,
            "notes": raw.notes,
            "hsn_sac": raw.hsn_sac,
            "unit": raw.unit,
            "quantity": raw.quantity,
            "unit_price": raw.unit_price,
            "gst_rate": raw.gst_rate,
        }
        rows.append(
            EstimateItem(
                estimate=estimate,
                position=idx,
                product=d.get("product"),
                item_code=(d.get("item_code") or "").strip(),
                description=(d.get("description") or "").strip(),
                notes=(d.get("notes") or "").strip(),
                hsn_sac=(d.get("hsn_sac") or "").strip(),
                unit=(d.get("unit") or "Nos").strip(),
                quantity=d["quantity"],
                unit_price=d["unit_price"],
                gst_rate=d["gst_rate"],
                line_amount=money(line_calc["line_amount"]),
                taxable_amount=money(line_calc["taxable_amount"]),
                cgst_amount=money(line_calc["cgst_amount"]),
                sgst_amount=money(line_calc["sgst_amount"]),
                igst_amount=money(line_calc["igst_amount"]),
                line_total=money(line_calc["line_total"]),
            )
        )
    EstimateItem.objects.bulk_create(rows)
    return estimate


class EstimateSerializer(serializers.ModelSerializer):
    customer = OrgScopedPrimaryKeyField(queryset=Customer.objects.all())
    items = EstimateItemSerializer(many=True)
    is_intra_state = serializers.BooleanField(read_only=True)

    class Meta:
        model = Estimate
        fields = [
            "id", "number", "status", "customer",
            "bill_to_name", "bill_to_gstin", "bill_to_address", "bill_to_state", "ship_to_address",
            "place_of_supply", "supplier_state", "is_intra_state", "estimate_date", "valid_until",
            "notes", "terms", "items",
            "subtotal", "taxable_total", "cgst_total", "sgst_total", "igst_total",
            "total_tax", "round_off", "grand_total", "converted_invoice",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "number", "status", "bill_to_name", "bill_to_gstin", "bill_to_address",
            "bill_to_state", "ship_to_address", "supplier_state", "subtotal", "taxable_total",
            "cgst_total", "sgst_total", "igst_total", "total_tax", "round_off", "grand_total",
            "converted_invoice", "created_at", "updated_at",
        ]
        extra_kwargs = {"place_of_supply": {"required": False}}

    def validate_place_of_supply(self, value):
        if value and value not in GST_STATES.values():
            raise serializers.ValidationError("Select a valid Indian state or union territory.")
        return value

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("Add at least one line item.")
        if len(value) > MAX_LINES:
            raise serializers.ValidationError(f"An estimate can have at most {MAX_LINES} line items.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop("items")
        est = Estimate(**validated_data)
        return _recalculate_and_save(est, items, is_new=True)

    @transaction.atomic
    def update(self, instance, validated_data):
        if instance.status == Estimate.Status.CONVERTED:
            raise serializers.ValidationError({"detail": "Converted estimates cannot be edited."})
        items = validated_data.pop("items", None)
        for k, v in validated_data.items():
            setattr(instance, k, v)
        if items is None:
            items = list(instance.items.all())
        return _recalculate_and_save(instance, items)


def convert_estimate_to_invoice(estimate: Estimate, user) -> Invoice:
    if estimate.status == Estimate.Status.CONVERTED and estimate.converted_invoice_id:
        raise serializers.ValidationError({"detail": "This estimate has already been converted to an invoice."})
    if estimate.customer.is_archived:
        raise serializers.ValidationError({"detail": "Cannot convert estimate for an archived customer."})

    items_payload = [
        {
            "product": it.product,
            "item_code": it.item_code,
            "description": it.description,
            "notes": it.notes,
            "hsn_sac": it.hsn_sac,
            "unit": it.unit,
            "quantity": it.quantity,
            "unit_price": it.unit_price,
            "gst_rate": it.gst_rate,
        }
        for it in estimate.items.all()
    ]
    inv = Invoice(
        organization=estimate.organization,
        customer=estimate.customer,
        place_of_supply=estimate.place_of_supply,
        invoice_date=estimate.estimate_date,
        notes=estimate.notes,
        terms=estimate.terms,
        created_by=user,
    )
    invoice_service.save_draft(inv, items_payload, is_new=True)
    estimate.status = Estimate.Status.CONVERTED
    estimate.converted_invoice = inv
    estimate.save(update_fields=["status", "converted_invoice", "updated_at"])
    return inv