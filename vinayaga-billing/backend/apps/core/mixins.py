class OrganizationQuerySetMixin:
    """For DRF viewsets: only return the requesting user's organization data."""

    def get_queryset(self):
        qs = super().get_queryset()
        return qs.filter(organization_id=self.request.user.organization_id)

    def perform_create(self, serializer):
        serializer.save(organization_id=self.request.user.organization_id)
