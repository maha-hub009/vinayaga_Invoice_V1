import datetime as dt
from decimal import Decimal

from django.db.models import F, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.money import money
from apps.core.permissions import HasOrganization
from apps.invoices import selectors
from apps.invoices.models import Invoice
from apps.invoices.serializers import InvoiceListSerializer

ZERO = Decimal("0.00")


def _month_windows(today: dt.date, months: int = 6):
    year, month = today.year, today.month
    windows = []
    for _ in range(months):
        start = dt.date(year, month, 1)
        if month == 12:
            end = dt.date(year + 1, 1, 1) - dt.timedelta(days=1)
            year, month = year + 1, 1
        else:
            end = dt.date(year, month + 1, 1) - dt.timedelta(days=1)
            month += 1
        windows.append((start, end, start.strftime("%b %Y")))
        # step backward for next iteration
        prev_month = start.month - 1 or 12
        prev_year = start.year - 1 if start.month == 1 else start.year
        year, month = prev_year, prev_month
    windows.reverse()
    return windows


class DashboardSummaryView(APIView):
    permission_classes = [HasOrganization]

    def get(self, request):
        org = request.user.organization
        today = timezone.localdate()

        base_qs = Invoice.objects.filter(organization=org)
        issued_qs = base_qs.exclude(status__in=[Invoice.Status.DRAFT, Invoice.Status.CANCELLED])

        totals = issued_qs.aggregate(
            total_invoiced=Coalesce(Sum("grand_total"), Value(ZERO)),
            amount_received=Coalesce(Sum("amount_paid"), Value(ZERO)),
            taxable_total=Coalesce(Sum("taxable_total"), Value(ZERO)),
            cgst_total=Coalesce(Sum("cgst_total"), Value(ZERO)),
            sgst_total=Coalesce(Sum("sgst_total"), Value(ZERO)),
            igst_total=Coalesce(Sum("igst_total"), Value(ZERO)),
            total_tax=Coalesce(Sum("total_tax"), Value(ZERO)),
        )

        total_invoiced = money(totals["total_invoiced"])
        amount_received = money(totals["amount_received"])
        outstanding_balance = money(
            issued_qs.aggregate(
                bal=Coalesce(Sum(F("grand_total") - F("amount_paid")), Value(ZERO))
            )["bal"]
        )

        status_counts = {
            status_name: selectors.filter_by_display_status(base_qs, status_name, today).count()
            for status_name in selectors.DISPLAY_STATUSES
        }

        monthly_sales = []
        for start, end, label in _month_windows(today, months=6):
            m_qs = issued_qs.filter(invoice_date__gte=start, invoice_date__lte=end)
            agg = m_qs.aggregate(
                invoiced=Coalesce(Sum("grand_total"), Value(ZERO)),
                received=Coalesce(Sum("amount_paid"), Value(ZERO)),
            )
            monthly_sales.append(
                {
                    "month": label,
                    "invoiced": str(money(agg["invoiced"])),
                    "received": str(money(agg["received"])),
                }
            )

        recent_invoices = InvoiceListSerializer(
            base_qs.order_by("-created_at", "-id")[:5], many=True
        ).data

        return Response(
            {
                "totals": {
                    "total_invoiced": str(total_invoiced),
                    "amount_received": str(amount_received),
                    "outstanding_balance": str(outstanding_balance),
                },
                "status_counts": status_counts,
                "gst_summary": {
                    "taxable_total": str(money(totals["taxable_total"])),
                    "cgst_total": str(money(totals["cgst_total"])),
                    "sgst_total": str(money(totals["sgst_total"])),
                    "igst_total": str(money(totals["igst_total"])),
                    "total_tax": str(money(totals["total_tax"])),
                },
                "monthly_sales": monthly_sales,
                "recent_invoices": recent_invoices,
            }
        )