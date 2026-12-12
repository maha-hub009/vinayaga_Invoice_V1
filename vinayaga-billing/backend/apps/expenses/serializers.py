from rest_framework import serializers

from apps.core.money import money

from .models import Expense


class ExpenseSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Expense
        fields = [
            "id", "title", "category", "category_display", "expense_date",
            "vendor_name", "reference_number", "taxable_amount", "gst_amount",
            "total_amount", "notes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "category_display", "total_amount", "created_at", "updated_at"]

    def validate_title(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("Enter an expense title.")
        return value

    def create(self, validated_data):
        taxable = money(validated_data["taxable_amount"])
        gst = money(validated_data.get("gst_amount") or 0)
        validated_data["taxable_amount"] = taxable
        validated_data["gst_amount"] = gst
        validated_data["total_amount"] = money(taxable + gst)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        taxable = money(validated_data.get("taxable_amount", instance.taxable_amount))
        gst = money(validated_data.get("gst_amount", instance.gst_amount))
        validated_data["taxable_amount"] = taxable
        validated_data["gst_amount"] = gst
        validated_data["total_amount"] = money(taxable + gst)
        return super().update(instance, validated_data)
