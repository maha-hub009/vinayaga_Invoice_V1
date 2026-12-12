from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models.functions import Lower

from apps.core.models import OrganizationOwnedModel


class Product(OrganizationOwnedModel):
    name = models.CharField(max_length=200)
    item_code = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    unit = models.CharField(max_length=20, default="Nos")
    selling_price = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(0)])
    gst_rate = models.DecimalField(
        max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    hsn_sac = models.CharField(
        max_length=8, blank=True, validators=[RegexValidator(r"^\d{4,8}$", "HSN/SAC must be 4 to 8 digits.")]
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                Lower("item_code"), "organization", name="uniq_item_code_per_org",
                condition=~models.Q(item_code=""),
            ),
            models.CheckConstraint(condition=models.Q(selling_price__gte=0), name="product_price_non_negative"),
            models.CheckConstraint(
                condition=models.Q(gst_rate__gte=0, gst_rate__lte=100), name="product_gst_rate_range"
            ),
        ]
        indexes = [models.Index(fields=["organization", "is_active", "name"])]

    def __str__(self):
        return self.name
