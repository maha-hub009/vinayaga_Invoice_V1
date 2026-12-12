from django.core.exceptions import ValidationError

from .gst import is_valid_gstin


def validate_gstin(value):
    if value and not is_valid_gstin(value):
        raise ValidationError("Enter a valid GSTIN (format and checksum check failed).")
