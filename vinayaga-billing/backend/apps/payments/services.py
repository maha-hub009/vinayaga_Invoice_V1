from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.services import diff_changes, log_action, snapshot
from apps.core.money import money
from apps.invoices.models import Invoice

from .models import Payment

ZERO = Decimal("0.00")
TRACKED_FIELDS = ["payment_date", "amount", "method", "reference_number", "notes"]
REDACTED_FIELDS = {"reference_number", "notes"}


def _next_receipt_number(organization, payment_date) -> str:
    year = payment_date.year if hasattr(payment_date, "year") else timezone.localdate().year
    existing_count = Payment.objects.filter(organization=organization).count() + 1
    while True:
        candidate = f"RCT-{year}-{existing_count:04d}"
        if not Payment.objects.filter(organization=organization, receipt_number=candidate).exists():
            return candidate
        existing_count += 1


def recalculate_invoice_amount_paid(invoice: Invoice) -> Invoice:
    paid = money(
        sum(
            (money(p.amount) for p in invoice.payments.filter(is_void=False)),
            ZERO,
        )
    )
    grand_total = money(invoice.grand_total)
    if paid > grand_total:
        raise ValidationError({"amount": ["Total payments cannot exceed the invoice grand total."]})
    invoice.amount_paid = paid
    invoice.save(update_fields=["amount_paid", "updated_at"])
    return invoice


@transaction.atomic
def record_payment(
    *,
    request,
    invoice: Invoice,
    amount,
    payment_date,
    method: str,
    reference_number: str = "",
    notes: str = "",
) -> Payment:
    org = request.user.organization
    locked_invoice = (
        Invoice.objects.select_for_update()
        .select_related("customer", "organization")
        .get(pk=invoice.pk, organization=org)
    )

    if locked_invoice.status in (Invoice.Status.DRAFT, Invoice.Status.CANCELLED):
        raise ValidationError(
            {"invoice": [f"Cannot record a payment on a {locked_invoice.get_status_display().lower()} invoice."]}
        )

    amt = money(amount)
    if amt <= ZERO:
        raise ValidationError({"amount": ["Payment amount must be greater than zero."]})

    current_balance = money(locked_invoice.grand_total - locked_invoice.amount_paid)
    if amt > current_balance:
        raise ValidationError(
            {"amount": [f"Payment amount (₹{amt}) exceeds remaining balance due (₹{current_balance})."]}
        )

    receipt_number = _next_receipt_number(org, payment_date)
    payment = Payment.objects.create(
        organization=org,
        invoice=locked_invoice,
        receipt_number=receipt_number,
        payment_date=payment_date,
        amount=amt,
        method=method,
        reference_number=(reference_number or "").strip(),
        notes=(notes or "").strip(),
        recorded_by=request.user,
    )

    recalculate_invoice_amount_paid(locked_invoice)

    log_action(
        request,
        "payment.recorded",
        payment,
        summary=f"{payment.receipt_number} on {locked_invoice.number or f'Draft #{locked_invoice.pk}'}",
        changes={
            "invoice_id": locked_invoice.pk,
            "invoice_number": locked_invoice.number or "",
            "amount": str(payment.amount),
            "method": payment.method,
            "new_amount_paid": str(locked_invoice.amount_paid),
            "new_balance_due": str(money(locked_invoice.grand_total - locked_invoice.amount_paid)),
        },
    )
    return payment


@transaction.atomic
def update_payment(*, request, payment: Payment, validated_data: dict) -> Payment:
    locked_payment = (
        Payment.objects.select_for_update()
        .select_related("invoice")
        .get(pk=payment.pk, organization=payment.organization)
    )
    if locked_payment.is_void:
        raise ValidationError({"detail": "Voided payments cannot be edited."})

    locked_invoice = Invoice.objects.select_for_update().get(pk=locked_payment.invoice_id)
    before = snapshot(locked_payment, TRACKED_FIELDS)

    new_amount = money(validated_data.get("amount", locked_payment.amount))
    if new_amount <= ZERO:
        raise ValidationError({"amount": ["Payment amount must be greater than zero."]})

    other_paid = money(
        sum(
            (
                money(p.amount)
                for p in locked_invoice.payments.filter(is_void=False).exclude(pk=locked_payment.pk)
            ),
            ZERO,
        )
    )
    max_allowed = money(locked_invoice.grand_total - other_paid)
    if new_amount > max_allowed:
        raise ValidationError(
            {"amount": [f"Updated amount (₹{new_amount}) exceeds maximum allowed for this invoice (₹{max_allowed})."]}
        )

    for field in ("payment_date", "method", "reference_number", "notes"):
        if field in validated_data:
            val = validated_data[field]
            setattr(locked_payment, field, val.strip() if isinstance(val, str) else val)

    locked_payment.amount = new_amount
    locked_payment.save()

    recalculate_invoice_amount_paid(locked_invoice)
    changes = diff_changes(before, snapshot(locked_payment, TRACKED_FIELDS), redact=REDACTED_FIELDS)
    if changes:
        log_action(
            request,
            "payment.updated",
            locked_payment,
            summary=f"{locked_payment.receipt_number} ({locked_invoice.number or locked_invoice.pk})",
            changes=changes,
        )
    return locked_payment


@transaction.atomic
def void_payment(*, request, payment: Payment, reason: str = "") -> Payment:
    locked_payment = (
        Payment.objects.select_for_update()
        .select_related("invoice")
        .get(pk=payment.pk, organization=payment.organization)
    )
    if locked_payment.is_void:
        raise ValidationError({"detail": "This payment is already voided."})

    locked_invoice = Invoice.objects.select_for_update().get(pk=locked_payment.invoice_id)
    locked_payment.is_void = True
    locked_payment.void_reason = (reason or "").strip() or "Voided by administrator"
    locked_payment.voided_at = timezone.now()
    locked_payment.save(update_fields=["is_void", "void_reason", "voided_at", "updated_at"])

    recalculate_invoice_amount_paid(locked_invoice)

    log_action(
        request,
        "payment.voided",
        locked_payment,
        summary=f"{locked_payment.receipt_number} ({locked_invoice.number or locked_invoice.pk})",
        changes={
            "amount": str(locked_payment.amount),
            "void_reason": locked_payment.void_reason,
            "new_amount_paid": str(locked_invoice.amount_paid),
            "new_balance_due": str(money(locked_invoice.grand_total - locked_invoice.amount_paid)),
        },
    )
    return locked_payment