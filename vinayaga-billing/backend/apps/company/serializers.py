import re

from rest_framework import serializers

from apps.core.gst import GST_STATES, is_valid_gstin

from .models import CompanyProfile, NumberSequence
from .numbering import DEFAULT_NUMBER_TEMPLATE, format_number

MAX_LOGO_BYTES = 2 * 1024 * 1024
ALLOWED_LOGO_FORMATS = {"JPEG", "PNG", "WEBP"}  # SVG is refused on purpose (script risk)
ALLOWED_TEMPLATE_RE = re.compile(r"^[A-Za-z0-9\-/{}_]+$")


class CompanyProfileSerializer(serializers.ModelSerializer):
    logo = serializers.ImageField(required=False, allow_null=True)

    class Meta:
        model = CompanyProfile
        fields = [
            "id", "name", "address", "state", "country", "pin_code", "phone", "email", "website",
            "gstin", "gstin_verified", "logo", "authorized_signatory", "bank_details", "currency",
            "financial_year_start_month", "default_payment_terms_days", "invoice_footer",
            "terms_and_conditions",
        ]
        read_only_fields = ["id"]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Company name is required.")
        return value

    def validate_gstin(self, value):
        value = (value or "").strip().upper()
        if value and not is_valid_gstin(value):
            raise serializers.ValidationError("Enter a valid GSTIN (format and checksum check failed).")
        return value

    def validate_state(self, value):
        if value not in GST_STATES.values():
            raise serializers.ValidationError("Select a valid Indian state or union territory.")
        return value

    def validate_currency(self, value):
        value = value.strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", value):
            raise serializers.ValidationError("Use a 3-letter currency code such as INR.")
        return value

    def validate_financial_year_start_month(self, value):
        if not 1 <= value <= 12:
            raise serializers.ValidationError("Choose a month between 1 and 12.")
        return value

    def validate_default_payment_terms_days(self, value):
        if value > 365:
            raise serializers.ValidationError("Payment terms cannot exceed 365 days.")
        return value

    def validate_logo(self, value):
        if value is None:
            return value
        if value.size > MAX_LOGO_BYTES:
            raise serializers.ValidationError("Logo must be 2 MB or smaller.")
        image = getattr(value, "image", None)
        if image is None or image.format not in ALLOWED_LOGO_FORMATS:
            raise serializers.ValidationError("Upload a PNG, JPEG or WebP image.")
        return value

    def update(self, instance, validated_data):
        old_logo = instance.logo.name if "logo" in validated_data else ""
        # A changed GSTIN must be re-verified unless the caller says otherwise in the same request.
        if "gstin" in validated_data and validated_data["gstin"] != instance.gstin:
            validated_data.setdefault("gstin_verified", False)
        instance = super().update(instance, validated_data)
        if old_logo and old_logo != instance.logo.name:
            instance.logo.storage.delete(old_logo)
        return instance


class NumberSequenceSerializer(serializers.ModelSerializer):
    preview = serializers.SerializerMethodField()

    class Meta:
        model = NumberSequence
        fields = ["prefix", "fy_label", "number_template", "next_number", "padding", "preview"]

    def get_preview(self, obj):
        return format_number(obj.prefix, obj.fy_label, obj.next_number, obj.padding, obj.number_template)

    def validate_prefix(self, value):
        value = value.strip()
        if not re.fullmatch(r"[A-Za-z0-9\-]{0,20}", value):
            raise serializers.ValidationError("Use only letters, numbers and hyphens (max 20).")
        return value

    def validate_fy_label(self, value):
        value = value.strip()
        if not re.fullmatch(r"(\d{4}-\d{2})?", value):
            raise serializers.ValidationError("Use the format 2026-27, or leave blank.")
        return value

    def validate_number_template(self, value):
        value = (value or "").strip() or DEFAULT_NUMBER_TEMPLATE
        if not ALLOWED_TEMPLATE_RE.match(value):
            raise serializers.ValidationError(
                "Template can only contain letters, numbers, hyphens, slashes, and placeholders {PREFIX}, {FY}, {NUM}."
            )
        upper = value.upper()
        if "{NUM}" not in upper:
            raise serializers.ValidationError("Template must include {NUM}.")
        return upper

    def validate_next_number(self, value):
        if value < 1:
            raise serializers.ValidationError("Must be at least 1.")
        return value

    def validate_padding(self, value):
        if not 1 <= value <= 10:
            raise serializers.ValidationError("Choose between 1 and 10 digits.")
        return value