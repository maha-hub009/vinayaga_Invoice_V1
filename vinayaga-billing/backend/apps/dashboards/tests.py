import datetime as dt
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.company.models import CompanyProfile
from apps.customers.models import Customer
from apps.invoices.models import Invoice
from apps.invoices.services import invoice_service

PASSWORD = "Str0ng-pass-123"
GSTIN_TN = "33ARYPB5059M1Z8"
TODAY = dt.date.today()


def make_item(**kw):
    base = {"description": "Machined Part", "quantity": "2", "unit_price": "1000", "gst_rate": "18"}
    base.update(kw)
    return base


class DashboardSummaryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org_a = CompanyProfile.objects.create(
            name="Vinayaga Engineering Works",
            address="12 Industrial Estate, Coimbatore",
            state="Tamil Nadu",
            gstin=GSTIN_TN,
            gstin_verified=True,
        )
        self.org_b = CompanyProfile.objects.create(name="Other Org", state="Tamil Nadu")
        self.admin_a = User.objects.create_user(
            email="admin@vew.test", password=PASSWORD, role=User.Role.ADMIN, organization=self.org_a
        )
        self.admin_b = User.objects.create_user(
            email="admin@other.test", password=PASSWORD, role=User.Role.ADMIN, organization=self.org_b
        )
        self.cust_a = Customer.objects.create(organization=self.org_a, name="Client A", state="Tamil Nadu")
        self.cust_b = Customer.objects.create(organization=self.org_b, name="Client B", state="Tamil Nadu")
        self.client = APIClient()
        self.client.force_authenticate(self.admin_a)

    def _create_finalized(self, customer, org, **inv_kw):
        inv = Invoice(
            organization=org,
            customer=customer,
            invoice_date=inv_kw.pop("invoice_date", TODAY),
            due_date=inv_kw.pop("due_date", TODAY + dt.timedelta(days=30)),
            **inv_kw,
        )
        invoice_service.save_draft(inv, [make_item()], is_new=True)
        return invoice_service.finalize(inv)

    def test_empty_database_returns_zero_totals(self):
        r = self.client.get("/api/dashboard/summary/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["totals"]["total_invoiced"], "0.00")
        self.assertEqual(r.data["totals"]["amount_received"], "0.00")
        self.assertEqual(r.data["totals"]["outstanding_balance"], "0.00")
        self.assertEqual(r.data["recent_invoices"], [])

    def test_excludes_draft_and_cancelled_and_isolates_orgs(self):
        # Draft in Org A (ignored in issued totals)
        draft = Invoice(organization=self.org_a, customer=self.cust_a, invoice_date=TODAY)
        invoice_service.save_draft(draft, [make_item(unit_price="5000")], is_new=True)

        # Finalized invoice in Org A (2360.00 total, 600.00 paid -> 1760.00 balance)
        inv1 = self._create_finalized(self.cust_a, self.org_a)
        Invoice.objects.filter(pk=inv1.pk).update(amount_paid=Decimal("600.00"))

        # Cancelled invoice in Org A (excluded from issued totals)
        inv2 = self._create_finalized(self.cust_a, self.org_a)
        invoice_service.cancel(inv2, "Duplicate entry")

        # Finalized invoice in Org B (must not leak into Org A)
        self._create_finalized(self.cust_b, self.org_b)

        r = self.client.get("/api/dashboard/summary/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["totals"]["total_invoiced"], "2360.00")
        self.assertEqual(r.data["totals"]["amount_received"], "600.00")
        self.assertEqual(r.data["totals"]["outstanding_balance"], "1760.00")
        self.assertEqual(r.data["gst_summary"]["cgst_total"], "180.00")
        self.assertEqual(r.data["gst_summary"]["sgst_total"], "180.00")
        self.assertEqual(r.data["status_counts"]["draft"], 1)
        self.assertEqual(r.data["status_counts"]["partially_paid"], 1)
        self.assertEqual(r.data["status_counts"]["cancelled"], 1)
        self.assertEqual(len(r.data["recent_invoices"]), 3)