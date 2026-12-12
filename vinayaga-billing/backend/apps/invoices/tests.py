import datetime as dt
from decimal import Decimal

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.catalog.models import Product
from apps.company.models import CompanyProfile, NumberSequence
from apps.customers.models import Customer
from apps.invoices.models import Invoice

PASSWORD = "Str0ng-pass-123"
GSTIN_TN = "33ARYPB5059M1Z8"
TODAY = dt.date.today()


def item(**extra):
    data = {"description": "Shaft", "quantity": "2", "unit_price": "1000", "gst_rate": "18"}
    data.update(extra)
    return data


class InvoiceBase(TestCase):
    def setUp(self):
        cache.clear()
        self.org = CompanyProfile.objects.create(
            name="Org A", address="1 Main Rd, Coimbatore", state="Tamil Nadu", gstin=GSTIN_TN, gstin_verified=True,
            default_payment_terms_days=30, terms_and_conditions="Default terms",
        )
        self.org_b = CompanyProfile.objects.create(name="Org B", state="Tamil Nadu")
        mk = User.objects.create_user
        self.admin = mk(email="admin@a.test", password=PASSWORD, role="admin", organization=self.org)
        self.staff = mk(email="staff@a.test", password=PASSWORD, role="billing", organization=self.org)
        self.admin_b = mk(email="admin@b.test", password=PASSWORD, role="admin", organization=self.org_b)
        self.cust_tn = Customer.objects.create(organization=self.org, name="Local Co", state="Tamil Nadu", billing_address="Addr TN")
        self.cust_ka = Customer.objects.create(organization=self.org, name="Far Co", state="Karnataka")
        self.cust_b = Customer.objects.create(organization=self.org_b, name="Other Org Co", state="Tamil Nadu")
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def make(self, customer=None, items=None, **extra):
        body = {
            "customer": (customer or self.cust_tn).id,
            "invoice_date": str(TODAY),
            "items": items or [item()],
        }
        body.update(extra)
        r = self.client.post("/api/invoices/", body, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        return r.data

    def finalize(self, invoice_id):
        return self.client.post(f"/api/invoices/{invoice_id}/finalize/")


class CreateAndCalculateTests(InvoiceBase):
    def test_intra_state_invoice_totals(self):
        inv = self.make()
        self.assertEqual(inv["status"], "draft")
        self.assertIsNone(inv["number"])
        self.assertTrue(inv["is_intra_state"])
        self.assertEqual(inv["subtotal"], "2000.00")
        self.assertEqual(inv["cgst_total"], "180.00")
        self.assertEqual(inv["sgst_total"], "180.00")
        self.assertEqual(inv["igst_total"], "0.00")
        self.assertEqual(inv["grand_total"], "2360.00")
        self.assertEqual(inv["bill_to_name"], "Local Co")
        self.assertEqual(inv["items"][0]["line_total"], "2360.00")

    def test_multiple_dc_numbers_can_be_entered_on_separate_lines(self):
        dc_numbers = "\n".join(f"DC-{number:03}" for number in range(20))
        invoice = self.make(delivery_challan_reference=dc_numbers)
        self.assertEqual(invoice["delivery_challan_reference"], dc_numbers)

    def test_inter_state_invoice_uses_igst(self):
        inv = self.make(customer=self.cust_ka)
        self.assertEqual(inv["place_of_supply"], "Karnataka")
        self.assertFalse(inv["is_intra_state"])
        self.assertEqual((inv["cgst_total"], inv["sgst_total"], inv["igst_total"]), ("0.00", "0.00", "360.00"))

    def test_place_of_supply_can_be_overridden(self):
        inv = self.make(place_of_supply="Kerala")
        self.assertEqual(inv["igst_total"], "360.00")

    def test_discount_and_round_off(self):
        inv = self.make(items=[item(quantity="1", unit_price="100.10", gst_rate="5")])
        self.assertEqual(inv["grand_total"], "105.00")
        self.assertEqual(inv["round_off"], "-0.10")
        inv = self.make(items=[item(discount_type="percent", discount_value="10")])
        self.assertEqual(inv["total_discount"], "200.00")
        self.assertEqual(inv["grand_total"], "2124.00")

    def test_client_cannot_set_totals_or_number(self):
        inv = self.make(grand_total="1.00", number="HACK-1", amount_paid="999", status="paid")
        self.assertEqual(inv["grand_total"], "2360.00")
        self.assertIsNone(inv["number"])
        self.assertEqual(inv["amount_paid"], "0.00")
        self.assertEqual(inv["status"], "draft")

    def test_defaults_due_date_and_terms(self):
        inv = self.make()
        self.assertEqual(inv["due_date"], str(TODAY + dt.timedelta(days=30)))
        self.assertEqual(inv["terms"], "Default terms")
        self.cust_tn.payment_terms_days = 7
        self.cust_tn.save()
        self.assertEqual(self.make()["due_date"], str(TODAY + dt.timedelta(days=7)))

    def test_product_fields_are_copied(self):
        p = Product.objects.create(organization=self.org, name="Gear", item_code="G-1", hsn_sac="8483", unit="Set", selling_price=250, gst_rate=18)
        inv = self.make(items=[item(product=p.id, description="Gear")])
        self.assertEqual((inv["items"][0]["item_code"], inv["items"][0]["hsn_sac"], inv["items"][0]["unit"]), ("G-1", "8483", "Set"))

    def test_custom_charge_line_without_product(self):
        inv = self.make(items=[item(), item(description="Freight", quantity="1", unit_price="150", gst_rate="18")])
        self.assertEqual(len(inv["items"]), 2)
        self.assertEqual(inv["subtotal"], "2150.00")

    def test_invalid_input_rejected(self):
        bad_items = (
            [], [item(quantity="0")], [item(quantity="-2")], [item(unit_price="-1")], [item(gst_rate="150")],
            [item(description=" ")], [item(discount_type="amount", discount_value="99999")],
            [item(discount_type="percent", discount_value="101")], [item(unit_price="abc")],
        )
        for items in bad_items:
            r = self.client.post("/api/invoices/", {"customer": self.cust_tn.id, "invoice_date": str(TODAY), "items": items}, format="json")
            self.assertEqual(r.status_code, 400, items)
        self.assertEqual(Invoice.objects.count(), 0)

    def test_due_date_before_invoice_date_rejected(self):
        r = self.client.post("/api/invoices/", {"customer": self.cust_tn.id, "invoice_date": str(TODAY),
                                                 "due_date": str(TODAY - dt.timedelta(days=1)), "items": [item()]}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_archived_customer_rejected(self):
        self.cust_tn.is_archived = True
        self.cust_tn.save()
        r = self.client.post("/api/invoices/", {"customer": self.cust_tn.id, "invoice_date": str(TODAY), "items": [item()]}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_other_company_records_rejected(self):
        r = self.client.post("/api/invoices/", {"customer": self.cust_b.id, "invoice_date": str(TODAY), "items": [item()]}, format="json")
        self.assertEqual(r.status_code, 400)
        other_product = Product.objects.create(organization=self.org_b, name="X", selling_price=1, gst_rate=0)
        r = self.client.post("/api/invoices/", {"customer": self.cust_tn.id, "invoice_date": str(TODAY),
                                                 "items": [item(product=other_product.id)]}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_billing_staff_can_create(self):
        self.client.force_authenticate(self.staff)
        self.make()

    def test_requires_login(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get("/api/invoices/").status_code, (401, 403))

    def test_preview_matches_saved_totals(self):
        body = {"place_of_supply": "Tamil Nadu", "items": [item()]}
        r = self.client.post("/api/invoices/preview/", body, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["grand_total"], Decimal("2360.00"))
        self.assertEqual(Invoice.objects.count(), 0)
        body["place_of_supply"] = "Kerala"
        self.assertEqual(self.client.post("/api/invoices/preview/", body, format="json").data["igst_total"], Decimal("360.00"))
        body["items"] = [item(quantity="0")]
        self.assertEqual(self.client.post("/api/invoices/preview/", body, format="json").status_code, 400)


class DraftEditingTests(InvoiceBase):
    def test_edit_draft_replaces_items_and_recalculates(self):
        inv = self.make()
        r = self.client.patch(f"/api/invoices/{inv['id']}/", {"items": [item(quantity="1", unit_price="500", gst_rate="5")]}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["grand_total"], "525.00")
        self.assertEqual(len(r.data["items"]), 1)
        self.assertEqual(Invoice.objects.get(pk=inv["id"]).items.count(), 1)

    def test_changing_customer_updates_snapshot_and_tax_type(self):
        inv = self.make()
        r = self.client.patch(f"/api/invoices/{inv['id']}/", {"customer": self.cust_ka.id}, format="json")
        self.assertEqual(r.data["bill_to_name"], "Far Co")
        self.assertEqual(r.data["igst_total"], "360.00")

    def test_delete_draft_only(self):
        inv = self.make()
        self.assertEqual(self.client.delete(f"/api/invoices/{inv['id']}/").status_code, 204)
        inv2 = self.make()
        self.finalize(inv2["id"])
        self.assertEqual(self.client.delete(f"/api/invoices/{inv2['id']}/").status_code, 400)
        self.assertTrue(Invoice.objects.filter(pk=inv2["id"]).exists())


class FinalizeTests(InvoiceBase):
    def test_finalize_assigns_sequential_numbers(self):
        a, b = self.make(), self.make()
        ra = self.finalize(a["id"])
        self.assertEqual(ra.status_code, 200, ra.data)
        self.assertEqual(ra.data["number"], "INV/0001")
        self.assertEqual(ra.data["status"], "finalized")
        self.assertEqual(self.finalize(b["id"]).data["number"], "INV/0002")
        self.assertTrue(AuditLog.objects.filter(action="invoice.finalized").exists())

    def test_cannot_finalize_twice(self):
        inv = self.make()
        self.finalize(inv["id"])
        self.assertEqual(self.finalize(inv["id"]).status_code, 400)
        self.assertEqual(NumberSequence.objects.get(organization=self.org).next_number, 2)

    def test_finalized_invoice_is_frozen(self):
        inv = self.make()
        self.finalize(inv["id"])
        r = self.client.patch(f"/api/invoices/{inv['id']}/", {"notes": "changed"}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.client.patch(f"/api/invoices/{inv['id']}/", {"items": [item(unit_price="1")]}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Invoice.objects.get(pk=inv["id"]).grand_total, Decimal("2360.00"))

    def test_customer_edits_do_not_change_issued_invoice(self):
        inv = self.make()
        self.finalize(inv["id"])
        self.cust_tn.name = "Renamed Co"
        self.cust_tn.save()
        self.assertEqual(self.client.get(f"/api/invoices/{inv['id']}/").data["bill_to_name"], "Local Co")

    def test_company_snapshot_is_frozen(self):
        inv = self.make()
        r = self.finalize(inv["id"])
        self.assertEqual(r.data["company_snapshot"]["gstin"], GSTIN_TN)
        self.org.name = "Renamed"
        self.org.save()
        self.assertEqual(self.client.get(f"/api/invoices/{inv['id']}/").data["company_snapshot"]["name"], "Org A")

    def test_blocked_until_company_details_complete(self):
        inv = self.make()
        self.org.gstin_verified = False
        self.org.save()
        r = self.finalize(inv["id"])
        self.assertEqual(r.status_code, 400)
        self.assertIn("GSTIN", r.data["detail"])
        self.org.gstin_verified, self.org.address = True, ""
        self.org.save()
        self.assertIn("address", self.finalize(inv["id"]).data["detail"])
        self.assertEqual(Invoice.objects.get(pk=inv["id"]).status, "draft")
        self.assertIsNone(Invoice.objects.get(pk=inv["id"]).number)

    def test_blocked_for_archived_customer(self):
        inv = self.make()
        self.cust_tn.is_archived = True
        self.cust_tn.save()
        self.assertEqual(self.finalize(inv["id"]).status_code, 400)

    def test_zero_total_cannot_be_finalized(self):
        inv = self.make(items=[item(discount_type="percent", discount_value="100")])
        self.assertEqual(self.finalize(inv["id"]).status_code, 400)

    def test_financial_year_numbering_restarts(self):
        NumberSequence.objects.create(organization=self.org, doc_type="invoice", prefix="VEW", fy_label="2026-27", next_number=5)
        a = self.make(invoice_date="2027-03-31")
        b = self.make(invoice_date="2027-04-05")
        c = self.make(invoice_date="2027-04-06")
        self.assertEqual(self.finalize(a["id"]).data["number"], "VEW/2026-27/0005")
        self.assertEqual(self.finalize(b["id"]).data["number"], "VEW/2027-28/0001")
        self.assertEqual(self.finalize(c["id"]).data["number"], "VEW/2027-28/0002")
        self.assertEqual(NumberSequence.objects.filter(organization=self.org).count(), 2)

    def test_fy_boundary_april_1_starts_new_sequence(self):
        NumberSequence.objects.create(
            organization=self.org, doc_type="invoice", prefix="VEW", fy_label="2026-27", next_number=10
        )
        march_inv = self.make(invoice_date="2027-03-31")
        april_inv = self.make(invoice_date="2027-04-01")
        self.assertEqual(self.finalize(march_inv["id"]).data["number"], "VEW/2026-27/0010")
        self.assertEqual(self.finalize(april_inv["id"]).data["number"], "VEW/2027-28/0001")

    def test_numbers_are_per_company(self):
        self.make()
        other = APIClient()
        other.force_authenticate(self.admin_b)
        self.org_b.address, self.org_b.gstin, self.org_b.gstin_verified = "Addr", GSTIN_TN, True
        self.org_b.save()
        r = other.post("/api/invoices/", {"customer": self.cust_b.id, "invoice_date": str(TODAY), "items": [item()]}, format="json")
        self.assertEqual(other.post(f"/api/invoices/{r.data['id']}/finalize/").data["number"], "INV/0001")

    def test_database_blocks_duplicate_numbers(self):
        a = self.make()
        self.finalize(a["id"])
        b = Invoice.objects.get(pk=self.make()["id"])
        b.number = "INV/0001"
        with self.assertRaises(IntegrityError), transaction.atomic():
            b.save()

    def test_reused_number_is_reported_not_crashed(self):
        a = self.make()
        self.finalize(a["id"])
        NumberSequence.objects.filter(organization=self.org).update(next_number=1)  # admin lowered the counter
        b = self.make()
        r = self.finalize(b["id"])
        self.assertEqual(r.status_code, 400)
        self.assertIn("already used", r.data["detail"])
        self.assertEqual(Invoice.objects.get(pk=b["id"]).status, "draft")


class StatusAndCancelTests(InvoiceBase):
    def test_mark_sent_and_display_status(self):
        inv = self.make()
        self.assertEqual(self.client.post(f"/api/invoices/{inv['id']}/mark-sent/").status_code, 400)
        self.finalize(inv["id"])
        r = self.client.post(f"/api/invoices/{inv['id']}/mark-sent/")
        self.assertEqual((r.data["status"], r.data["display_status"]), ("sent", "sent"))

    def test_overdue_and_payment_based_statuses(self):
        inv = self.make(invoice_date="2020-01-01", due_date="2020-01-31")
        self.finalize(inv["id"])
        self.assertEqual(self.client.get(f"/api/invoices/{inv['id']}/").data["display_status"], "overdue")
        Invoice.objects.filter(pk=inv["id"]).update(amount_paid=Decimal("2360.00"))
        self.assertEqual(self.client.get(f"/api/invoices/{inv['id']}/").data["display_status"], "paid")
        fresh = self.make()
        self.finalize(fresh["id"])
        Invoice.objects.filter(pk=fresh["id"]).update(amount_paid=Decimal("100.00"))
        r = self.client.get(f"/api/invoices/{fresh['id']}/")
        self.assertEqual(r.data["display_status"], "partially_paid")
        self.assertEqual(r.data["balance_due"], "2260.00")

    def test_list_status_filters(self):
        self.make()
        a = self.make(); self.finalize(a["id"])
        b = self.make(); self.finalize(b["id"]); self.client.post(f"/api/invoices/{b['id']}/mark-sent/")
        c = self.make(invoice_date="2020-01-01", due_date="2020-01-31"); self.finalize(c["id"])
        d = self.make(); self.finalize(d["id"]); Invoice.objects.filter(pk=d["id"]).update(amount_paid=Decimal("2360.00"))
        e = self.make(); self.finalize(e["id"]); Invoice.objects.filter(pk=e["id"]).update(amount_paid=Decimal("10.00"))
        counts = {s: self.client.get(f"/api/invoices/?status={s}").data["count"]
                  for s in ("draft", "finalized", "sent", "overdue", "paid", "partially_paid", "cancelled")}
        self.assertEqual(counts, {"draft": 1, "finalized": 1, "sent": 1, "overdue": 1, "paid": 1, "partially_paid": 1, "cancelled": 0})
        self.assertEqual(self.client.get("/api/invoices/").data["count"], 6)

    def test_cancel_rules(self):
        inv = self.make()
        self.assertEqual(self.client.post(f"/api/invoices/{inv['id']}/cancel/", {"reason": "Mistake"}, format="json").status_code, 400)
        self.finalize(inv["id"])
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.post(f"/api/invoices/{inv['id']}/cancel/", {"reason": "Mistake"}, format="json").status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post(f"/api/invoices/{inv['id']}/cancel/", {}, format="json").status_code, 400)
        r = self.client.post(f"/api/invoices/{inv['id']}/cancel/", {"reason": "Wrong customer"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual((r.data["status"], r.data["number"]), ("cancelled", "INV/0001"))
        self.assertTrue(AuditLog.objects.filter(action="invoice.cancelled").exists())
        self.assertEqual(self.finalize(self.make()["id"]).data["number"], "INV/0002")  # number is never reused

    def test_cannot_cancel_with_payments(self):
        inv = self.make()
        self.finalize(inv["id"])
        Invoice.objects.filter(pk=inv["id"]).update(amount_paid=Decimal("1.00"))
        r = self.client.post(f"/api/invoices/{inv['id']}/cancel/", {"reason": "Mistake"}, format="json")
        self.assertEqual(r.status_code, 400)


class ListAndIsolationTests(InvoiceBase):
    def test_search_and_date_filters(self):
        self.make(po_reference="PO-777", invoice_date="2026-01-10")
        self.make(customer=self.cust_ka, invoice_date="2026-03-10")
        self.assertEqual(self.client.get("/api/invoices/?search=PO-777").data["count"], 1)
        self.assertEqual(self.client.get("/api/invoices/?search=Far").data["count"], 1)
        self.assertEqual(self.client.get("/api/invoices/?date_from=2026-02-01").data["count"], 1)
        self.assertEqual(self.client.get("/api/invoices/?date_to=2026-02-01").data["count"], 1)
        self.assertEqual(self.client.get(f"/api/invoices/?customer={self.cust_ka.id}").data["count"], 1)
        self.assertEqual(self.client.get("/api/invoices/?date_from=garbage").status_code, 400)

    def test_ordering(self):
        self.make(items=[item(unit_price="1")]); self.make(items=[item(unit_price="9")])
        totals = [i["grand_total"] for i in self.client.get("/api/invoices/?ordering=-grand_total").data["results"]]
        self.assertEqual(totals, sorted(totals, key=Decimal, reverse=True))

    def test_organization_isolation(self):
        inv = self.make()
        other = APIClient()
        other.force_authenticate(self.admin_b)
        self.assertEqual(other.get("/api/invoices/").data["count"], 0)
        for method, url in (("get", ""), ("patch", ""), ("delete", ""), ("post", "finalize/"), ("post", "cancel/")):
            r = getattr(other, method)(f"/api/invoices/{inv['id']}/{url}")
            self.assertEqual(r.status_code, 404, (method, url))

    def test_organization_isolation_on_mark_sent(self):
        inv = self.make()
        self.finalize(inv["id"])
        other = APIClient()
        other.force_authenticate(self.admin_b)
        self.assertEqual(other.post(f"/api/invoices/{inv['id']}/mark-sent/").status_code, 404)
        self.assertEqual(Invoice.objects.get(pk=inv["id"]).status, "finalized")