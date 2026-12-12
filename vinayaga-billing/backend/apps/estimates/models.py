from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.core.models import OrganizationOwnedModel, TimeStampedModel

ZERO = Decimal("0.00")


class Estimate(OrganizationOwnedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SENT = "sent", "Sent"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        CONVERTED = "converted", "Converted"

    number = models.CharField(max_length=50, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT, related_name="estimates")

    bill_to_name = models.CharField(max_length=200, blank=True)
    bill_to_gstin = models.CharField(max_length=15, blank=True)
    bill_to_address = models.TextField(blank=True)
    bill_to_state = models.CharField(max_length=60, blank=True)
    ship_to_address = models.TextField(blank=True)

    place_of_supply = models.CharField(max_length=60)
    supplier_state = models.CharField(max_length=60)
    estimate_date = models.DateField()
    valid_until = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    terms = models.TextField(blank=True)

    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    taxable_total = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    cgst_total = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    sgst_total = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    igst_total = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    total_tax = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    round_off = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    grand_total = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)

    converted_invoice = models.ForeignKey(
        "invoices.Invoice",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="source_estimates",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        ordering = ["-estimate_date", "-id"]
        indexes = [models.Index(fields=["organization", "status", "estimate_date"])]

    def __str__(self):
        return self.number or f"Estimate #{self.pk}"

    @property
    def is_intra_state(self):
        return self.supplier_state == self.place_of_supply


class EstimateItem(TimeStampedModel):
    estimate = models.ForeignKey(Estimate, on_delete=models.CASCADE, related_name="items")
    position = models.PositiveSmallIntegerField(default=0)
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    item_code = models.CharField(max_length=50, blank=True)
    description = models.CharField(max_length=500)
    notes = models.TextField(blank=True)
    hsn_sac = models.CharField(max_length=8, blank=True)
    unit = models.CharField(max_length=20, default="Nos")
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2)

    line_amount = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    taxable_amount = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    cgst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    sgst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    igst_amount = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    line_total = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self):
        return self.description