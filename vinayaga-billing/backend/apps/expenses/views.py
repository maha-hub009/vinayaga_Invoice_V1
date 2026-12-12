from rest_framework import viewsets
from rest_framework.filters import OrderingFilter, SearchFilter

from apps.audit.services import log_action
from apps.core.mixins import OrganizationQuerySetMixin
from apps.core.pagination import StandardPagination
from apps.core.permissions import HasOrganization

from .models import Expense
from .serializers import ExpenseSerializer


class ExpenseViewSet(OrganizationQuerySetMixin, viewsets.ModelViewSet):
    queryset = Expense.objects.select_related("organization")
    serializer_class = ExpenseSerializer
    permission_classes = [HasOrganization]
    pagination_class = StandardPagination
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["title", "vendor_name", "reference_number", "notes"]
    ordering_fields = ["expense_date", "total_amount", "category", "created_at"]
    ordering = ["-expense_date", "-id"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "list":
            p = self.request.query_params
            if p.get("category"):
                qs = qs.filter(category=p["category"])
            if p.get("date_from"):
                qs = qs.filter(expense_date__gte=p["date_from"])
            if p.get("date_to"):
                qs = qs.filter(expense_date__lte=p["date_to"])
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        serializer.save(organization=user.organization, recorded_by=user)
        log_action(self.request, "expense.created", serializer.instance, summary=serializer.instance.title)

    def perform_update(self, serializer):
        serializer.save()
        log_action(self.request, "expense.updated", serializer.instance, summary=serializer.instance.title)

    def perform_destroy(self, instance):
        log_action(self.request, "expense.deleted", instance, summary=instance.title)
        instance.delete()