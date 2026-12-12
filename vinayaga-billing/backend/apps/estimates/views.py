from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response

from apps.audit.services import log_action
from apps.core.mixins import OrganizationQuerySetMixin
from apps.core.pagination import StandardPagination
from apps.core.permissions import HasOrganization
from apps.invoices.serializers import InvoiceSerializer

from .models import Estimate
from .serializers import EstimateSerializer, convert_estimate_to_invoice


class EstimateViewSet(OrganizationQuerySetMixin, viewsets.ModelViewSet):
    queryset = Estimate.objects.select_related("customer", "organization", "converted_invoice").prefetch_related("items")
    serializer_class = EstimateSerializer
    permission_classes = [HasOrganization]
    pagination_class = StandardPagination
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["number", "bill_to_name", "customer__name"]
    ordering_fields = ["estimate_date", "valid_until", "grand_total", "created_at"]
    ordering = ["-estimate_date", "-id"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "list" and self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        serializer.save(organization=user.organization, created_by=user)
        log_action(self.request, "estimate.created", serializer.instance, summary=serializer.instance.number)

    def perform_update(self, serializer):
        serializer.save()
        log_action(self.request, "estimate.updated", serializer.instance, summary=serializer.instance.number)

    @action(detail=True, methods=["post"])
    def send(self, request, pk=None):
        est = self.get_object()
        est.status = Estimate.Status.SENT
        est.save(update_fields=["status", "updated_at"])
        log_action(request, "estimate.sent", est, summary=est.number)
        return Response(self.get_serializer(est).data)

    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        est = self.get_object()
        est.status = Estimate.Status.ACCEPTED
        est.save(update_fields=["status", "updated_at"])
        log_action(request, "estimate.accepted", est, summary=est.number)
        return Response(self.get_serializer(est).data)

    @action(detail=True, methods=["post"])
    def decline(self, request, pk=None):
        est = self.get_object()
        est.status = Estimate.Status.DECLINED
        est.save(update_fields=["status", "updated_at"])
        log_action(request, "estimate.declined", est, summary=est.number)
        return Response(self.get_serializer(est).data)

    @action(detail=True, methods=["post"], url_path="convert-to-invoice")
    def convert_to_invoice(self, request, pk=None):
        with transaction.atomic():
            est = Estimate.objects.select_for_update().get(pk=self.get_object().pk)
            inv = convert_estimate_to_invoice(est, request.user)
        log_action(
            request,
            "estimate.converted",
            est,
            summary=f"{est.number} -> Draft #{inv.pk}",
            changes={"invoice_id": inv.pk},
        )
        return Response(InvoiceSerializer(inv, context={"request": request}).data, status=status.HTTP_201_CREATED)