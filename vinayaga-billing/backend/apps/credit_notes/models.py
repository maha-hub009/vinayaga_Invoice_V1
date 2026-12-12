from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from apps.core.models import OrganizationOwnedModel

ZERO = Decimal("0.00")


class CreditNote(OrganizationOwnedModel):
    class Status(models.TextChoices):
        ISSUED = "issued", "Issued"
        VOID = "void", "Void"

    number = models.CharField(max_length=50)
    invoice = models.ForeignKey("invoices.Invoice", on_delete=models.PROTECT, related_name="credit_notes")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ISSUED)
    credit_date = models.DateField(default=timezone.localdate)
    reason = models.TextField()
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        ordering = ["-credit_date", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "number"],
                name="uniq_credit_note_number_per_org",
            ),
        ]

    def __str__(self):
        return f"{self.number} ({self.amount})"