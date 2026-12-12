import io

import openpyxl
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Product
from apps.company.models import CompanyProfile

PASSWORD = "Str0ng-pass-123"
HEADER = "name,item_code,description,unit,selling_price,gst_rate,hsn_sac,status\n"


def payload(**extra):
    data = {"name": "Shaft", "item_code": "SH-001", "unit": "Nos", "selling_price": "1500.50", "gst_rate": "18"}
    data.update(extra)
    return data


def csv_file(body, header=HEADER):
    return SimpleUploadedFile("products.csv", (header + body).encode("utf-8"), content_type="text/csv")


def xlsx_file(rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["name", "item_code", "description", "unit", "selling_price", "gst_rate", "hsn_sac", "status"])
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return SimpleUploadedFile(
        "products.xlsx",
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


class ProductApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org_a = CompanyProfile.objects.create(name="Org A")
        self.org_b = CompanyProfile.objects.create(name="Org B")
        mk = User.objects.create_user
        self.admin = mk(email="admin@a.test", password=PASSWORD, role="admin", organization=self.org_a)
        self.staff = mk(email="staff@a.test", password=PASSWORD, role="billing", organization=self.org_a)
        self.admin_b = mk(email="admin@b.test", password=PASSWORD, role="admin", organization=self.org_b)
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def create(self, **extra):
        r = self.client.post("/api/products/", payload(**extra), format="json")
        self.assertEqual(r.status_code, 201, r.data)
        return r.data

    def test_requires_login_and_starts_empty(self):
        self.assertEqual(self.client.get("/api/products/").data["count"], 0)
        self.client.force_authenticate(None)
        self.assertIn(self.client.get("/api/products/").status_code, (401, 403))

    def test_create_product_money_is_exact(self):
        p = self.create()
        self.assertEqual(p["selling_price"], "1500.50")
        self.assertEqual(p["gst_rate"], "18.00")
        self.assertTrue(p["is_active"])

    def test_billing_staff_can_manage_products(self):
        self.client.force_authenticate(self.staff)
        p = self.create(item_code="ST-1")
        r = self.client.patch(f"/api/products/{p['id']}/", {"is_active": False}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_validation(self):
        for bad in (
            {"selling_price": "-1"}, {"selling_price": "abc"}, {"gst_rate": "101"}, {"gst_rate": "-5"},
            {"hsn_sac": "12"}, {"hsn_sac": "ABCD"}, {"name": " "}, {"unit": " "},
        ):
            r = self.client.post("/api/products/", payload(item_code="X", **bad), format="json")
            self.assertEqual(r.status_code, 400, bad)

    def test_gst_rate_is_required_never_assumed(self):
        data = payload()
        del data["gst_rate"]
        self.assertEqual(self.client.post("/api/products/", data, format="json").status_code, 400)

    def test_zero_rate_is_allowed(self):
        self.assertEqual(self.create(item_code="EX-1", gst_rate="0")["gst_rate"], "0.00")

    def test_duplicate_item_code_per_company(self):
        self.create(item_code="AB-1")
        r = self.client.post("/api/products/", payload(item_code="ab-1", name="Other"), format="json")
        self.assertEqual(r.status_code, 400)
        other = APIClient()
        other.force_authenticate(self.admin_b)
        self.assertEqual(other.post("/api/products/", payload(item_code="AB-1"), format="json").status_code, 201)

    def test_blank_item_codes_may_repeat(self):
        self.create(item_code="", name="One")
        self.create(item_code="", name="Two")

    def test_organization_isolation(self):
        p = self.create()
        other = APIClient()
        other.force_authenticate(self.admin_b)
        self.assertEqual(other.get("/api/products/").data["count"], 0)
        self.assertEqual(other.get(f"/api/products/{p['id']}/").status_code, 404)

    def test_filters_search_ordering(self):
        self.create(name="Bolt", item_code="B1", gst_rate="5", selling_price="10")
        self.create(name="Nut", item_code="N1", gst_rate="18", selling_price="5", hsn_sac="7318")
        a = self.create(name="Old", item_code="O1", gst_rate="18", selling_price="1")
        self.client.patch(f"/api/products/{a['id']}/", {"is_active": False}, format="json")
        self.assertEqual(self.client.get("/api/products/?status=active").data["count"], 2)
        self.assertEqual(self.client.get("/api/products/?status=inactive").data["count"], 1)
        self.assertEqual(self.client.get("/api/products/?gst_rate=18").data["count"], 2)
        self.assertEqual(self.client.get("/api/products/?search=7318").data["count"], 1)
        prices = [p["selling_price"] for p in self.client.get("/api/products/?ordering=selling_price").data["results"]]
        self.assertEqual(prices, ["1.00", "5.00", "10.00"])

    def test_no_delete(self):
        p = self.create()
        self.assertEqual(self.client.delete(f"/api/products/{p['id']}/").status_code, 405)

    # ---- CSV & XLSX ----
    def test_template_has_header_only(self):
        r = self.client.get("/api/products/template/")
        self.assertTrue(r["Content-Type"].startswith("text/csv"))
        self.assertEqual(len(r.content.decode("utf-8-sig").strip().splitlines()), 1)

    def test_export_escapes_formulas_and_respects_company(self):
        self.create(name="=cmd|' /C calc'!A0", item_code="E1")
        other = APIClient()
        other.force_authenticate(self.admin_b)
        other.post("/api/products/", payload(item_code="B-ONLY"), format="json")
        text = self.client.get("/api/products/export/").content.decode("utf-8-sig")
        self.assertIn("'=cmd", text)
        self.assertNotIn("B-ONLY", text)

    def test_import_success(self):
        body = "Gear,G-1,Spur gear,Nos,250.00,18,8483,active\nService,S-1,,Hrs,500,0,9987,inactive\n"
        r = self.client.post("/api/products/import/", {"file": csv_file(body)}, format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["created"], 2)
        self.assertFalse(Product.objects.get(item_code="S-1").is_active)
        self.assertEqual(Product.objects.get(item_code="G-1").organization_id, self.org_a.id)

    def test_import_xlsx_success(self):
        upload = xlsx_file([
            ["CNC Shaft", "XLS-1", "Precision shaft", "Nos", 1450.0, 18, 8483, "active"],
            ["Scrap", "XLS-2", "", "Kg", 120, 0, "7204", "inactive"],
        ])
        r = self.client.post("/api/products/import/", {"file": upload}, format="multipart")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["created"], 2)
        p = Product.objects.get(item_code="XLS-1")
        self.assertEqual(p.hsn_sac, "8483")
        self.assertEqual(str(p.selling_price), "1450.00")

    def test_import_dry_run_saves_nothing(self):
        r = self.client.post("/api/products/import/?dry_run=true", {"file": csv_file("Gear,G-1,,Nos,250,18,,\n")}, format="multipart")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["count"], 1)
        self.assertEqual(Product.objects.count(), 0)

    def test_import_is_all_or_nothing(self):
        body = "Good,G-1,,Nos,250,18,,\nBad,G-2,,Nos,abc,18,,\nAlso bad,G-3,,Nos,5,,,\n"
        r = self.client.post("/api/products/import/", {"file": csv_file(body)}, format="multipart")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["error_count"], 2)
        self.assertEqual(sorted(e["row"] for e in r.data["errors"]), [3, 4])
        self.assertEqual(Product.objects.count(), 0)

    def test_import_rejects_duplicates(self):
        self.create(item_code="G-1")
        r = self.client.post("/api/products/import/", {"file": csv_file("Gear,g-1,,Nos,250,18,,\n")}, format="multipart")
        self.assertEqual(r.status_code, 400)
        body = "A,X-1,,Nos,1,5,,\nB,x-1,,Nos,2,5,,\n"
        r = self.client.post("/api/products/import/", {"file": csv_file(body)}, format="multipart")
        self.assertEqual(r.status_code, 400)
        self.assertIn("repeats", r.data["errors"][0]["message"])

    def test_import_file_level_errors(self):
        r = self.client.post("/api/products/import/", {"file": csv_file("A,1,18\n", header="name,price,gst\n")}, format="multipart")
        self.assertEqual(r.status_code, 400)
        self.assertIn("Missing", r.data["detail"])
        r = self.client.post("/api/products/import/", {}, format="multipart")
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/products/import/", {"file": csv_file("")}, format="multipart")
        self.assertEqual(r.status_code, 400)

    def test_import_bad_status_value(self):
        r = self.client.post("/api/products/import/", {"file": csv_file("A,,,Nos,1,5,,maybe\n")}, format="multipart")
        self.assertEqual(r.status_code, 400)