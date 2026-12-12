import datetime as dt
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.company.models import CompanyProfile
from apps.customers.models import Customer
from apps.invoices.models import Invoice
from apps.invoices.services import invoice_service
from apps.payments.models import Payment

PASSWORD = "Str0ng-pass-123"
GSTIN_TN = "33ARYPB5059M1Z8"
TODAY = dt.date.today()


def make_item(**kw):
    base = {"description": "CNC Component", "quantity": "2", "unit_price": "1000", "gst_rate": "18"}
    base.update(kw)
    return base  # grand_total = 2360.00 intra-state TN


class PaymentApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org_a = CompanyProfile.objects.create(
            name="Vinayaga Engineering Works",
            address="45 SIDCO Industrial Estate, Coimbatore",
            state="Tamil Nadu",
            gstin=GSTIN_TN,
            gstin_verified=True,
        )
        self.org_b = CompanyProfile.objects.create(name="Other Org", state="Tamil Nadu")
        self.admin_a = User.objects.create_user(
            email="admin@vew.test", password=PASSWORD, role=User.Role.ADMIN, organization=self.org_a
        )
        self.staff_a = User.objects.create_user(
            email="staff@vew.test", password=PASSWORD, role=User.Role.BILLING, organization=self.org_a
        )
        self.admin_b = User.objects.create_user(
            email="admin@other.test", password=PASSWORD, role=User.Role.ADMIN, organization=self.org_b
        )
        self.cust_a = Customer.objects.create(organization=self.org_a, name="Client A", state="Tamil Nadu")
        self.cust_b = Customer.objects.create(organization=self.org_b, name="Client B", state="Tamil Nadu")
        self.client = APIClient()
        self.client.force_authenticate(self.admin_a)

        draft = Invoice(organization=self.org_a, customer=self.cust_a, invoice_date=TODAY)
        invoice_service.save_draft(draft, [make_item()], is_new=True)
        self.invoice = invoice_service.finalize(draft)  # 2360.00

    def test_partial_then_full_payment_updates_balance_and_status(self):
        r1 = self.client.post(
            "/api/payments/",
            {"invoice": self.invoice.id, "payment_date": str(TODAY), "amount": "1000.00", "method": "upi", "reference_number": "UPI-101"},
            format="json",
        )
        self.assertEqual(r1.status_code, 201, r1.data)
        self.assertEqual(r1.data["invoice_balance_due"], "1360.00")

        inv_after_1 = self.client.get(f"/api/invoices/{self.invoice.id}/").data
        self.assertEqual(inv_after_1["amount_paid"], "1000.00")
        self.assertEqual(inv_after_1["balance_due"], "1360.00")
        self.assertEqual(inv_after_1["display_status"], "partially_paid")

        r2 = self.client.post(
            "/api/payments/",
            {"invoice": self.invoice.id, "payment_date": str(TODAY), "amount": "1360.00", "method": "bank_transfer"},
            format="json",
        )
        self.assertEqual(r2.status_code, 201, r2.data)
        self.assertEqual(r2.data["invoice_balance_due"], "0.00")

        inv_after_2 = self.client.get(f"/api/invoices/{self.invoice.id}/").data
        self.assertEqual(inv_after_2["amount_paid"], "2360.00")
        self.assertEqual(inv_after_2["balance_due"], "0.00")
        self.assertEqual(inv_after_2["display_status"], "paid")
        self.assertTrue(AuditLog.objects.filter(action="payment.recorded").count() == 2)

    def test_rejects_overpayment_and_draft_invoice_payment(self):
        over = self.client.post(
            "/api/payments/",
            {"invoice": self.invoice.id, "payment_date": str(TODAY), "amount": "2360.01", "method": "cash"},
            format="json",
        )
        self.assertEqual(over.status_code, 400)

        draft = Invoice(organization=self.org_a, customer=self.cust_a, invoice_date=TODAY)
        invoice_service.save_draft(draft, [make_item()], is_new=True)
        on_draft = self.client.post(
            "/api/payments/",
            {"invoice": draft.id, "payment_date": str(TODAY), "amount": "100.00", "method": "cash"},
            format="json",
        )
        self.assertEqual(on_draft.status_code, 400)

    def test_void_payment_restores_balance_and_requires_admin(self):
        created = self.client.post(
            "/api/payments/",
            {"invoice": self.invoice.id, "payment_date": str(TODAY), "amount": "500.00", "method": "cash"},
            format="json",
        ).data

        self.client.force_authenticate(self.staff_a)
        forbidden = self.client.post(f"/api/payments/{created['id']}/void/", {"reason": "Wrong"}, format="json")
        self.assertEqual(forbidden.status_code, 403)

        self.client.force_authenticate(self.admin_a)
        voided = self.client.post(f"/api/payments/{created['id']}/void/", {"reason": "Cheque bounced"}, format="json")
        self.assertEqual(voided.status_code, 200)
        self.assertTrue(voided.data["is_void"])
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.amount_paid, Decimal("0.00"))
        self.assertEqual(self.invoice.balance_due, Decimal("2360.00"))

    def test_receipt_pdf_and_organization_isolation(self):
        created = self.client.post(
            "/api/payments/",
            {"invoice": self.invoice.id, "payment_date": str(TODAY), "amount": "500.00", "method": "upi"},
            format="json",
        ).data
        pdf_res = self.client.get(f"/api/payments/{created['id']}/receipt-pdf/")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res["Content-Type"], "application/pdf")
        self.assertTrue(pdf_res.content.startswith(b"%PDF"))

        other = APIClient()
        other.force_authenticate(self.admin_b)
        self.assertEqual(other.get("/api/payments/").data["count"], 0)
        self.assertEqual(other.get(f"/api/payments/{created['id']}/").status_code, 404)
        self.assertEqual(Payment.objects.count(), 1)