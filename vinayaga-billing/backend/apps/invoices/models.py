from django.conf import settings
from django.db import models

from apps.core.models import OrganizationOwnedModel, TimeStampedModel


class Invoice(OrganizationOwnedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        FINALIZED = "finalized", "Finalized"
        SENT = "sent", "Sent"
        CANCELLED = "cancelled", "Cancelled"

    # Stored status is the lifecycle only. Paid / partially paid / overdue are derived
    # from amount_paid and the due date (see selectors.display_status).
    number = models.CharField(max_length=50, null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT, related_name="invoices")

    # Customer details copied onto the invoice, so later edits to the customer never change it.
    bill_to_name = models.CharField(max_length=200, blank=True)
    bill_to_gstin = models.CharField(max_length=15, blank=True)
    bill_to_address = models.TextField(blank=True)
    bill_to_state = models.CharField(max_length=60, blank=True)
    ship_to_address = models.TextField(blank=True)

    place_of_supply = models.CharField(max_length=60)
    supplier_state = models.CharField(max_length=60)
    invoice_date = models.DateField()
    due_date = models.DateField()
    po_reference = models.CharField(max_length=100, blank=True)
    delivery_challan_reference = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    terms = models.TextField(blank=True)

    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_discount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    taxable_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    cgst_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    sgst_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    igst_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_tax = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    round_off = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    grand_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    amount_paid = models.DecimalField(max_digits=14, decimal_places=2, default=0)  # kept in step by Phase 5

    company_snapshot = models.JSONField(default=dict, blank=True)  # company details frozen at finalisation
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    finalized_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-invoice_date", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "number"], condition=models.Q(number__isnull=False),
                name="uniq_invoice_number_per_org",
            ),
            models.CheckConstraint(condition=models.Q(amount_paid__gte=0), name="invoice_paid_non_negative"),
        ]
        indexes = [
            models.Index(fields=["organization", "status", "invoice_date"]),
            models.Index(fields=["organization", "due_date"]),
        ]

    def __str__(self):
        return self.number or f"Draft #{self.pk}"

    @property
    def is_intra_state(self):
        return self.supplier_state == self.place_of_supply

    @property
    def balance_due(self):
        return self.grand_total - self.amount_paid


class InvoiceItem(TimeStampedModel):
    class DiscountType(models.TextChoices):
        PERCENT = "percent", "Percent"
        AMOUNT = "amount", "Amount"

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="items")
    position = models.PositiveSmallIntegerField(default=0)
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    item_code = models.CharField(max_length=50, blank=True)
    description = models.CharField(max_length=500)
    notes = models.TextField(blank=True)
    hsn_sac = models.CharField(max_length=8, blank=True)
    unit = models.CharField(max_length=20, default="Nos")
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    discount_type = models.CharField(max_length=7, choices=DiscountType.choices, blank=True)
    discount_value = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2)

    line_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    taxable_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    cgst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    sgst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    igst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    line_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta:
        ordering = ["position", "id"]
        constraints = [models.CheckConstraint(condition=models.Q(quantity__gt=0), name="invoice_item_qty_positive")]

    def __str__(self):
        return self.description