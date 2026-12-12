from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response

from apps.audit.services import diff_changes, log_action, snapshot
from apps.core.mixins import OrganizationQuerySetMixin
from apps.core.pagination import StandardPagination
from apps.core.permissions import HasOrganization, IsAdminRole

from .models import Customer
from .serializers import CustomerSerializer

TRACKED = [
    "name", "contact_person", "billing_address", "shipping_address", "phone", "email",
    "gstin", "state", "country", "payment_terms_days", "notes",
]
REDACTED = {"billing_address", "shipping_address", "phone", "email", "notes", "contact_person"}


class CustomerViewSet(OrganizationQuerySetMixin, viewsets.ModelViewSet):
    """Billing staff and administrators can add and edit customers; only administrators archive them."""

    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    permission_classes = [HasOrganization]
    pagination_class = StandardPagination
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["name", "contact_person", "gstin", "email", "phone"]
    ordering_fields = ["name", "state", "created_at"]
    ordering = ["name"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action in ("archive", "unarchive"):
            return [IsAdminRole()]
        return super().get_permissions()

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "list":
            params = self.request.query_params
            status = params.get("status", "active")
            if status == "active":
                qs = qs.filter(is_archived=False)
            elif status == "archived":
                qs = qs.filter(is_archived=True)
            if params.get("state"):
                qs = qs.filter(state=params["state"])
        return qs

    def perform_create(self, serializer):
        super().perform_create(serializer)
        c = serializer.instance
        log_action(self.request, "customer.created", c, summary=c.name)

    def perform_update(self, serializer):
        before = snapshot(serializer.instance, TRACKED)
        c = serializer.save()
        changes = diff_changes(before, snapshot(c, TRACKED), redact=REDACTED)
        if changes:
            log_action(self.request, "customer.updated", c, summary=c.name, changes=changes)

    def _set_archived(self, request, value):
        customer = self.get_object()
        if customer.is_archived != value:
            customer.is_archived = value
            customer.save(update_fields=["is_archived", "updated_at"])
            log_action(request, "customer.archived" if value else "customer.unarchived", customer, summary=customer.name)
        return Response(self.get_serializer(customer).data)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        return self._set_archived(request, True)

    @action(detail=True, methods=["post"])
    def unarchive(self, request, pk=None):
        return self._set_archived(request, False)
