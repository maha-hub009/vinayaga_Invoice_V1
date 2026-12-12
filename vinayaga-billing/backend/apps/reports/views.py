import csv
from decimal import Decimal

from django.db.models import F, Sum, Value
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.csv_io import safe_cell
from apps.core.money import money
from apps.core.permissions import HasOrganization
from apps.expenses.models import Expense
from apps.invoices.models import Invoice

ZERO = Decimal("0.00")


def _filtered_invoices(request):
    qs = (
        Invoice.objects.filter(organization=request.user.organization)
        .exclude(status__in=[Invoice.Status.DRAFT, Invoice.Status.CANCELLED])
        .order_by("-invoice_date", "-id")
    )
    p = request.query_params
    if p.get("date_from"):
        qs = qs.filter(invoice_date__gte=p["date_from"])
    if p.get("date_to"):
        qs = qs.filter(invoice_date__lte=p["date_to"])
    return qs


class SalesRegisterReportView(APIView):
    permission_classes = [HasOrganization]

    def get(self, request):
        qs = _filtered_invoices(request)
        if request.query_params.get("format") == "csv":
            response = HttpResponse(content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = 'attachment; filename="sales-register.csv"'
            response.write("\ufeff")
            writer = csv.writer(response)
            writer.writerow([
                "invoice_number", "invoice_date", "due_date", "customer", "gstin",
                "place_of_supply", "taxable_total", "cgst_total", "sgst_total", "igst_total",
                "grand_total", "amount_paid", "balance_due",
            ])
            for inv in qs:
                writer.writerow([
                    safe_cell(v)
                    for v in (
                        inv.number, inv.invoice_date, inv.due_date, inv.bill_to_name, inv.bill_to_gstin,
                        inv.place_of_supply, inv.taxable_total, inv.cgst_total, inv.sgst_total, inv.igst_total,
                        inv.grand_total, inv.amount_paid, money(inv.grand_total - inv.amount_paid),
                    )
                ])
            return response

        rows = [
            {
                "id": inv.id,
                "number": inv.number,
                "invoice_date": str(inv.invoice_date),
                "due_date": str(inv.due_date),
                "customer": inv.bill_to_name,
                "gstin": inv.bill_to_gstin,
                "place_of_supply": inv.place_of_supply,
                "taxable_total": str(money(inv.taxable_total)),
                "cgst_total": str(money(inv.cgst_total)),
                "sgst_total": str(money(inv.sgst_total)),
                "igst_total": str(money(inv.igst_total)),
                "grand_total": str(money(inv.grand_total)),
                "amount_paid": str(money(inv.amount_paid)),
                "balance_due": str(money(inv.grand_total - inv.amount_paid)),
            }
            for inv in qs
        ]
        agg = qs.aggregate(
            taxable=Coalesce(Sum("taxable_total"), Value(ZERO)),
            cgst=Coalesce(Sum("cgst_total"), Value(ZERO)),
            sgst=Coalesce(Sum("sgst_total"), Value(ZERO)),
            igst=Coalesce(Sum("igst_total"), Value(ZERO)),
            grand=Coalesce(Sum("grand_total"), Value(ZERO)),
            paid=Coalesce(Sum("amount_paid"), Value(ZERO)),
            balance=Coalesce(Sum(F("grand_total") - F("amount_paid")), Value(ZERO)),
        )
        exp_agg = Expense.objects.filter(organization=request.user.organization).aggregate(
            exp_total=Coalesce(Sum("total_amount"), Value(ZERO))
        )
        return Response(
            {
                "rows": rows,
                "summary": {
                    "taxable_total": str(money(agg["taxable"])),
                    "cgst_total": str(money(agg["cgst"])),
                    "sgst_total": str(money(agg["sgst"])),
                    "igst_total": str(money(agg["igst"])),
                    "grand_total": str(money(agg["grand"])),
                    "amount_paid": str(money(agg["paid"])),
                    "balance_due": str(money(agg["balance"])),
                    "expenses_total": str(money(exp_agg["exp_total"])),
                },
            }
        )