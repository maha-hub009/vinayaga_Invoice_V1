import re

from rest_framework import serializers

from .models import Product


class ProductSerializer(serializers.ModelSerializer):
    # Required on purpose: a GST rate must never be assumed.
    gst_rate = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100)
    selling_price = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0)

    class Meta:
        model = Product
        fields = [
            "id", "name", "item_code", "description", "unit", "selling_price", "gst_rate",
            "hsn_sac", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def _org_id(self):
        return self.context["request"].user.organization_id

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Product name is required.")
        return value

    def validate_item_code(self, value):
        value = value.strip()
        if value:
            qs = Product.objects.filter(organization_id=self._org_id(), item_code__iexact=value)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError("This item code is already used.")
        return value

    def validate_unit(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Unit is required.")
        return value

    def validate_hsn_sac(self, value):
        value = value.strip()
        if value and not re.fullmatch(r"\d{4,8}", value):
            raise serializers.ValidationError("HSN/SAC must be 4 to 8 digits.")
        return value
