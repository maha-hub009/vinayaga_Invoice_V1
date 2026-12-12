from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class OrganizationOwnedModel(TimeStampedModel):
    """Base for every business record: it always belongs to one organization."""

    organization = models.ForeignKey(
        "company.CompanyProfile", on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        abstract = True
