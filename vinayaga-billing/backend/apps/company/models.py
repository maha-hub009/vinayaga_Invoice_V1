from django.core.validators import RegexValidator
from django.db import models

from apps.core.models import TimeStampedModel
from apps.core.validators import validate_gstin
from .numbering import DEFAULT_NUMBER_TEMPLATE


class CompanyProfile(TimeStampedModel):
    name = models.CharField(max_length=200)
    address = models.TextField(blank=True)
    state = models.CharField(max_length=60, default="Tamil Nadu")
    country = models.CharField(max_length=60, default="India")
    pin_code = models.CharField(
        max_length=6, blank=True, validators=[RegexValidator(r"^\d{6}$", "Enter a 6-digit PIN code.")]
    )
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)
    gstin = models.CharField(max_length=15, blank=True, validators=[validate_gstin])
    gstin_verified = models.BooleanField(
        default=False, help_text="Tick only after checking against your GST registration."
    )
    logo = models.ImageField(upload_to="company/", blank=True)
    authorized_signatory = models.CharField(max_length=120, blank=True)
    bank_details = models.TextField(blank=True)
    currency = models.CharField(max_length=3, default="INR")
    financial_year_start_month = models.PositiveSmallIntegerField(default=4)  # April
    default_payment_terms_days = models.PositiveSmallIntegerField(default=30)
    invoice_footer = models.TextField(blank=True)
    terms_and_conditions = models.TextField(blank=True)

    def __str__(self):
        return self.name


class NumberSequence(TimeStampedModel):
    """Per-organization, per-document-type, per-financial-year counter."""

    class DocType(models.TextChoices):
        INVOICE = "invoice", "Invoice"
        ESTIMATE = "estimate", "Estimate"
        CREDIT_NOTE = "credit_note", "Credit note"

    organization = models.ForeignKey(CompanyProfile, on_delete=models.CASCADE, related_name="sequences")
    doc_type = models.CharField(max_length=20, choices=DocType.choices)
    prefix = models.CharField(max_length=20, default="INV")
    fy_label = models.CharField(max_length=9, blank=True, help_text="e.g. 2026-27, blank if not used")
    number_template = models.CharField(
        max_length=80,
        default=DEFAULT_NUMBER_TEMPLATE,
        help_text="Use {PREFIX}, {FY}, and {NUM}, e.g. {PREFIX}/{FY}/{NUM} or {PREFIX}-{NUM}",
    )
    next_number = models.PositiveIntegerField(default=1)
    padding = models.PositiveSmallIntegerField(default=4)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "doc_type", "fy_label"], name="uniq_sequence_scope"
            )
        ]

    def __str__(self):
        return f"{self.organization} {self.doc_type} {self.fy_label}"