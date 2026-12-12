from rest_framework import viewsets
from rest_framework.filters import OrderingFilter, SearchFilter

from apps.core.mixins import OrganizationQuerySetMixin
from apps.core.pagination import StandardPagination
from apps.core.permissions import HasOrganization

from .models import CreditNote
from .serializers import CreditNoteSerializer


class CreditNoteViewSet(OrganizationQuerySetMixin, viewsets.ModelViewSet):
    queryset = CreditNote.objects.select_related("invoice", "organization")
    serializer_class = CreditNoteSerializer
    permission_classes = [HasOrganization]
    pagination_class = StandardPagination
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["number", "invoice__number", "invoice__bill_to_name", "reason"]
    ordering_fields = ["credit_date", "amount", "created_at"]
    ordering = ["-credit_date", "-id"]
    http_method_names = ["get", "post", "head", "options"]