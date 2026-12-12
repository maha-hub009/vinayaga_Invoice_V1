from decimal import Decimal, InvalidOperation

from django.http import HttpResponse
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response

from apps.core.mixins import OrganizationQuerySetMixin
from apps.core.pagination import StandardPagination
from apps.core.permissions import HasOrganization, IsAdminRole

from .models import Payment
from .receipt_pdf import build_receipt_pdf
from .serializers import PaymentSerializer
from .services import record_payment, update_payment, void_payment


class PaymentViewSet(OrganizationQuerySetMixin, viewsets.ModelViewSet):
    queryset = Payment.objects.select_related("invoice", "invoice__customer", "organization")
    serializer_class = PaymentSerializer
    permission_classes = [HasOrganization]
    pagination_class = StandardPagination
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["receipt_number", "reference_number", "invoice__number", "invoice__bill_to_name"]
    ordering_fields = ["payment_date", "amount", "receipt_number", "created_at"]
    ordering = ["-payment_date", "-id"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action == "void":
            return [IsAdminRole()]
        return super().get_permissions()

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action != "list":
            return qs
        p = self.request.query_params
        if p.get("invoice", "").isdigit():
            qs = qs.filter(invoice_id=int(p["invoice"]))
        if p.get("method"):
            qs = qs.filter(method=p["method"])
        include_void = p.get("include_void", "").lower() in ("1", "true", "yes")
        if not include_void:
            qs = qs.filter(is_void=False)
        if p.get("date_from"):
            qs = qs.filter(payment_date__gte=p["date_from"])
        if p.get("date_to"):
            qs = qs.filter(payment_date__lte=p["date_to"])
        return qs

    def list(self, request, *args, **kwargs):
        try:
            return super().list(request, *args, **kwargs)
        except (ValueError, TypeError, InvalidOperation):
            raise ValidationError({"detail": "Invalid filter value."})

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = record_payment(
            request=request,
            invoice=serializer.validated_data["invoice"],
            amount=serializer.validated_data["amount"],
            payment_date=serializer.validated_data["payment_date"],
            method=serializer.validated_data["method"],
            reference_number=serializer.validated_data.get("reference_number", ""),
            notes=serializer.validated_data.get("notes", ""),
        )
        out = self.get_serializer(payment)
        return Response(out.data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        serializer.instance = update_payment(
            request=self.request,
            payment=self.get_object(),
            validated_data=serializer.validated_data,
        )

    @action(detail=True, methods=["post"])
    def void(self, request, pk=None):
        payment = void_payment(
            request=request,
            payment=self.get_object(),
            reason=request.data.get("reason", ""),
        )
        return Response(self.get_serializer(payment).data)

    @action(detail=True, methods=["get"], url_path="receipt-pdf")
    def receipt_pdf(self, request, pk=None):
        payment = self.get_object()
        pdf_bytes = build_receipt_pdf(payment)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="Receipt-{payment.receipt_number}.pdf"'
        return response