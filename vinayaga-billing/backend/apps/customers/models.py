from django.db import models
from django.db.models.functions import Lower

from apps.core.models import OrganizationOwnedModel
from apps.core.validators import validate_gstin


class Customer(OrganizationOwnedModel):
    name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=120, blank=True)
    billing_address = models.TextField(blank=True)
    shipping_address = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    gstin = models.CharField(max_length=15, blank=True, validators=[validate_gstin])
    state = models.CharField(max_length=60)
    country = models.CharField(max_length=60, default="India")
    payment_terms_days = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Blank = use the company default."
    )
    notes = models.TextField(blank=True)
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), "organization", name="uniq_customer_name_per_org"),
        ]
        indexes = [models.Index(fields=["organization", "is_archived", "name"])]

    def __str__(self):
        return self.name
