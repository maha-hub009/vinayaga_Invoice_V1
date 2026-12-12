from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .calculations import CalculationError, calculate_invoice
from .numbering import next_invoice_number

ITEM_INPUT_FIELDS = (
    "product", "item_code", "description", "notes", "hsn_sac", "unit", "quantity", "unit_price",
    "discount_type", "discount_value", "gst_rate",
)


def company_problems(company):
    problems = []
    if not company.name.strip():
        problems.append("company name")
    if not company.address.strip():
        problems.append("registered address")
    if not company.state:
        problems.append("state")
    if not company.gstin:
        problems.append("GSTIN")
    elif not company.gstin_verified:
        problems.append("GSTIN verification (tick the 'verified' box once you have checked it)")
    return problems


def company_snapshot(company):
    return {
        "name": company.name, "address": company.address, "state": company.state,
        "country": company.country, "pin_code": company.pin_code, "phone": company.phone,
        "email": company.email, "website": company.website, "gstin": company.gstin,
        "authorized_signatory": company.authorized_signatory, "bank_details": company.bank_details,
        "invoice_footer": company.invoice_footer, "currency": company.currency,
    }


def _snapshot_customer(invoice):
    c = invoice.customer
    invoice.bill_to_name = c.name
    invoice.bill_to_gstin = c.gstin
    invoice.bill_to_address = c.billing_address
    invoice.bill_to_state = c.state
    invoice.ship_to_address = c.shipping_address


def _line_inputs(items):
    out = []
    for it in items:
        get = it.get if isinstance(it, dict) else (lambda k, d=None, _it=it: getattr(_it, k, d))
        out.append({
            "quantity": get("quantity"),
            "unit_price": get("unit_price"),
            "gst_rate": get("gst_rate"),
            "discount_type": "",
            "discount_value": 0,
        })
    return out


def _calculate(invoice, items):
    try:
        return calculate_invoice(_line_inputs(items), invoice.is_intra_state)
    except CalculationError as exc:
        raise ValidationError({"items": [str(exc)]})


def _apply_totals(invoice, calc):
    for field in (
        "subtotal", "total_discount", "taxable_total", "cgst_total", "sgst_total",
        "igst_total", "total_tax", "round_off", "grand_total",
    ):
        setattr(invoice, field, calc[field])


def save_draft(invoice, items_data=None, is_new=False):
    """Create or update a draft. `items_data=None` keeps the existing lines and just recalculates."""
    company = invoice.organization
    customer = invoice.customer
    _snapshot_customer(invoice)
    invoice.supplier_state = company.state
    if not invoice.place_of_supply:
        invoice.place_of_supply = customer.state
    if not invoice.due_date:
        days = customer.payment_terms_days
        if days is None:
            days = company.default_payment_terms_days
        invoice.due_date = invoice.invoice_date + timedelta(days=days)
    if is_new and not invoice.terms:
        invoice.terms = company.terms_and_conditions

    if items_data is None:
        items_data = list(invoice.items.all())
    calc = _calculate(invoice, items_data)
    _apply_totals(invoice, calc)
    invoice.save()
    _replace_items(invoice, items_data, calc)
    return invoice


def _replace_items(invoice, items_data, calc):
    from apps.invoices.models import InvoiceItem

    rows = []
    for position, (data, line) in enumerate(zip(items_data, calc["lines"]), start=1):
        if isinstance(data, dict):
            values = {k: data[k] for k in ITEM_INPUT_FIELDS if k in data}
        else:
            values = {k: getattr(data, k) for k in ITEM_INPUT_FIELDS}
        values["notes"] = (values.get("notes") or "").strip()
        values["discount_type"] = ""
        values["discount_value"] = 0
        rows.append(InvoiceItem(invoice=invoice, position=position, **values, **line))
    invoice.items.all().delete()
    InvoiceItem.objects.bulk_create(rows)


def finalize(invoice):
    """Turn a draft into an official invoice: validate, recalculate, number and freeze it."""
    from apps.invoices.models import Invoice

    if invoice.status != Invoice.Status.DRAFT:
        raise ValidationError({"detail": "Only draft invoices can be finalized."})
    company = invoice.organization
    problems = company_problems(company)
    if problems:
        raise ValidationError(
            {"detail": "Complete the company settings before finalizing an invoice. Missing: " + ", ".join(problems) + "."}
        )
    if invoice.customer.is_archived:
        raise ValidationError({"detail": "This customer is archived. Unarchive them or choose another customer."})
    items = list(invoice.items.all())
    if not items:
        raise ValidationError({"detail": "Add at least one line item."})
    if invoice.due_date < invoice.invoice_date:
        raise ValidationError({"detail": "The due date cannot be before the invoice date."})

    _snapshot_customer(invoice)
    invoice.supplier_state = company.state
    calc = _calculate(invoice, items)
    if calc["grand_total"] <= 0:
        raise ValidationError({"detail": "The invoice total must be greater than zero."})
    _apply_totals(invoice, calc)

    try:
        with transaction.atomic():
            invoice.number = next_invoice_number(company, invoice.invoice_date)
            invoice.status = Invoice.Status.FINALIZED
            invoice.finalized_at = timezone.now()
            invoice.company_snapshot = company_snapshot(company)
            invoice.save()
            _replace_items(invoice, items, calc)
    except IntegrityError:
        raise ValidationError(
            {"detail": "That invoice number is already used. Set a higher 'next number' in company settings."}
        )
    return invoice


def mark_sent(invoice):
    from apps.invoices.models import Invoice

    if invoice.status == Invoice.Status.FINALIZED:
        invoice.status = Invoice.Status.SENT
        invoice.sent_at = timezone.now()
        invoice.save(update_fields=["status", "sent_at", "updated_at"])
    elif invoice.status != Invoice.Status.SENT:
        raise ValidationError({"detail": "Only finalized invoices can be marked as sent."})
    return invoice


def cancel(invoice, reason):
    from apps.invoices.models import Invoice

    reason = (reason or "").strip()
    if len(reason) < 3:
        raise ValidationError({"reason": ["Give a reason for cancelling."]})
    if invoice.status not in (Invoice.Status.FINALIZED, Invoice.Status.SENT):
        raise ValidationError({"detail": "Only finalized or sent invoices can be cancelled."})
    if invoice.amount_paid > 0:
        raise ValidationError({"detail": "This invoice has payments recorded. Void or refund them before cancelling."})
    invoice.status = Invoice.Status.CANCELLED
    invoice.cancelled_at = timezone.now()
    invoice.cancelled_reason = reason
    invoice.save(update_fields=["status", "cancelled_at", "cancelled_reason", "updated_at"])
    return invoice