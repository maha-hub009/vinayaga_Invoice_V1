import re

from rest_framework import serializers

from apps.core.gst import GST_STATES, is_valid_gstin

from .models import Customer

PHONE_RE = re.compile(r"^[0-9+\-() ]{7,20}$")


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = [
            "id", "name", "contact_person", "billing_address", "shipping_address", "phone", "email",
            "gstin", "state", "country", "payment_terms_days", "notes", "is_archived",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "is_archived", "created_at", "updated_at"]

    def _org_id(self):
        return self.context["request"].user.organization_id

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Customer name is required.")
        qs = Customer.objects.filter(organization_id=self._org_id(), name__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A customer with this name already exists.")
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

    def validate_phone(self, value):
        value = value.strip()
        if value and not PHONE_RE.match(value):
            raise serializers.ValidationError("Enter a valid phone number.")
        return value

    def validate_email(self, value):
        return value.strip().lower()

    def validate_payment_terms_days(self, value):
        if value is not None and value > 365:
            raise serializers.ValidationError("Payment terms cannot exceed 365 days.")
        return value

    def validate(self, attrs):
        gstin = attrs.get("gstin", self.instance.gstin if self.instance else "")
        state = attrs.get("state", self.instance.state if self.instance else "")
        if gstin and state and GST_STATES.get(gstin[:2]) != state:
            code_state = GST_STATES.get(gstin[:2], "unknown")
            raise serializers.ValidationError(
                {"gstin": f"GSTIN starts with {gstin[:2]} ({code_state}), which does not match the state {state}."}
            )
        return attrs
