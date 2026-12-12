import csv
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.http import HttpResponse
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from apps.audit.services import diff_changes, log_action, snapshot
from apps.core.mixins import OrganizationQuerySetMixin
from apps.core.pagination import StandardPagination
from apps.core.permissions import HasOrganization

from .csv_io import COLUMNS, CsvError, flatten_errors, read_rows, safe_cell
from .models import Product
from .serializers import ProductSerializer

TRACKED = ["name", "item_code", "description", "unit", "selling_price", "gst_rate", "hsn_sac", "is_active"]


class ProductViewSet(OrganizationQuerySetMixin, viewsets.ModelViewSet):
    """Products are deactivated, never deleted, so old invoices keep their references."""

    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [HasOrganization]
    pagination_class = StandardPagination
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["name", "item_code", "hsn_sac", "description"]
    ordering_fields = ["name", "item_code", "selling_price", "gst_rate", "created_at"]
    ordering = ["name"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action in ("list", "export"):
            params = self.request.query_params
            status = params.get("status", "all")
            if status == "active":
                qs = qs.filter(is_active=True)
            elif status == "inactive":
                qs = qs.filter(is_active=False)
            rate = params.get("gst_rate")
            if rate not in (None, ""):
                try:
                    qs = qs.filter(gst_rate=Decimal(rate))
                except InvalidOperation:
                    pass
        return qs

    def perform_create(self, serializer):
        super().perform_create(serializer)
        p = serializer.instance
        log_action(self.request, "product.created", p, summary=p.name)

    def perform_update(self, serializer):
        before = snapshot(serializer.instance, TRACKED)
        p = serializer.save()
        changes = diff_changes(before, snapshot(p, TRACKED))
        if changes:
            log_action(self.request, "product.updated", p, summary=p.name, changes=changes)

    # ----- CSV -----
    def _csv_response(self, filename):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        response.write("\ufeff")  # lets Excel read UTF-8
        return response, csv.writer(response)

    @action(detail=False, methods=["get"], url_path="template")
    def template(self, request):
        response, writer = self._csv_response("products-template.csv")
        writer.writerow(COLUMNS)
        return response

    @action(detail=False, methods=["get"], url_path="export")
    def export(self, request):
        response, writer = self._csv_response("products.csv")
        writer.writerow(COLUMNS)
        for p in self.filter_queryset(self.get_queryset()):
            writer.writerow(
                [safe_cell(v) for v in (
                    p.name, p.item_code, p.description, p.unit, p.selling_price, p.gst_rate, p.hsn_sac,
                    "active" if p.is_active else "inactive",
                )]
            )
        return response

    @action(detail=False, methods=["post"], url_path="import", parser_classes=[MultiPartParser, FormParser])
    def import_csv(self, request):
        upload = request.FILES.get("file")
        if not upload:
            return Response({"detail": "Choose a CSV or Excel (.xlsx) file to upload."}, status=400)
        dry_run = request.query_params.get("dry_run", "").lower() in ("1", "true", "yes")
        try:
            rows = read_rows(upload)
        except CsvError as exc:
            return Response({"detail": str(exc)}, status=400)

        errors, valid, seen_codes = [], [], {}
        for line, row in rows:
            status = row.get("status", "").lower()
            if status not in ("", "active", "inactive"):
                errors.append({"row": line, "message": "status must be 'active' or 'inactive'."})
                continue
            data = {
                "name": row.get("name", ""),
                "item_code": row.get("item_code", ""),
                "description": row.get("description", ""),
                "unit": row.get("unit", "") or "Nos",
                "selling_price": row.get("selling_price", ""),
                "gst_rate": row.get("gst_rate", ""),
                "hsn_sac": row.get("hsn_sac", ""),
                "is_active": status != "inactive",
            }
            serializer = ProductSerializer(data=data, context={"request": request})
            if not serializer.is_valid():
                errors.append({"row": line, "message": flatten_errors(serializer.errors)})
                continue
            code = serializer.validated_data.get("item_code", "").lower()
            if code:
                if code in seen_codes:
                    errors.append({"row": line, "message": f"item_code repeats row {seen_codes[code]}."})
                    continue
                seen_codes[code] = line
            valid.append(serializer)

        if errors:
            return Response(
                {
                    "detail": "No products were imported. Fix these rows and try again.",
                    "error_count": len(errors),
                    "errors": errors[:100],
                },
                status=400,
            )
        if dry_run:
            return Response({"valid": True, "count": len(valid)})
        with transaction.atomic():
            for serializer in valid:
                serializer.save(organization_id=request.user.organization_id)
        log_action(request, "product.imported", summary=f"{len(valid)} products imported")
        return Response({"created": len(valid)}, status=201)