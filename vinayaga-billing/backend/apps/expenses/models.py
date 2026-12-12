from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from apps.core.models import OrganizationOwnedModel

ZERO = Decimal("0.00")


class Expense(OrganizationOwnedModel):
    class Category(models.TextChoices):
        RAW_MATERIAL = "raw_material", "Raw Material"
        MACHINING = "machining", "Machining / Job Work"
        FREIGHT = "freight", "Freight & Transport"
        UTILITIES = "utilities", "Utilities & Power"
        RENT = "rent", "Rent & Maintenance"
        OFFICE = "office", "Office & Admin"
        OTHER = "other", "Other"

    title = models.CharField(max_length=200)
    category = models.CharField(max_length=24, choices=Category.choices, default=Category.OTHER)
    expense_date = models.DateField(default=timezone.localdate)
    vendor_name = models.CharField(max_length=200, blank=True)
    reference_number = models.CharField(max_length=100, blank=True)
    taxable_amount = models.DecimalField(
        max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    gst_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=ZERO, validators=[MinValueValidator(ZERO)]
    )
    total_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=ZERO, validators=[MinValueValidator(Decimal("0.01"))]
    )
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        ordering = ["-expense_date", "-id"]
        indexes = [models.Index(fields=["organization", "expense_date", "category"])]

    def __str__(self):
        return f"{self.title} ({self.total_amount})"