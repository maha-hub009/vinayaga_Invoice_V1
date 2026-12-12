from rest_framework import serializers


class OrgScopedPrimaryKeyField(serializers.PrimaryKeyRelatedField):
    """Only accepts records that belong to the requesting user's company."""

    def get_queryset(self):
        qs = super().get_queryset()
        request = self.context.get("request")
        if request is None or not request.user.is_authenticated:
            return qs.none()
        return qs.filter(organization_id=request.user.organization_id)
