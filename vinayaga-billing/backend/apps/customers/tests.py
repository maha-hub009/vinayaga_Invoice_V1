from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.company.models import CompanyProfile
from apps.core.gst import gstin_checksum_char

PASSWORD = "Str0ng-pass-123"
GSTIN_TN = "33ARYPB5059M1Z8"
_g = "29ABCDE1234F1Z"
GSTIN_KA = _g + gstin_checksum_char(_g)


def payload(**extra):
    data = {"name": "Test Customer", "state": "Tamil Nadu"}
    data.update(extra)
    return data


class CustomerApiTests(TestCase):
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
        r = self.client.post("/api/customers/", payload(**extra), format="json")
        self.assertEqual(r.status_code, 201, r.data)
        return r.data

    def test_requires_login(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get("/api/customers/").status_code, (401, 403))

    def test_starts_empty(self):
        self.assertEqual(self.client.get("/api/customers/").data["count"], 0)

    def test_create_with_matching_gstin(self):
        c = self.create(gstin=GSTIN_TN.lower(), email="A@B.com", phone="+91 98765 43210")
        self.assertEqual(c["gstin"], GSTIN_TN)
        self.assertEqual(c["email"], "a@b.com")
        self.assertTrue(AuditLog.objects.filter(action="customer.created").exists())

    def test_gstin_state_mismatch_rejected(self):
        r = self.client.post("/api/customers/", payload(gstin=GSTIN_KA), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("gstin", r.data)
        ok = self.client.post("/api/customers/", payload(gstin=GSTIN_KA, state="Karnataka"), format="json")
        self.assertEqual(ok.status_code, 201)

    def test_invalid_input_rejected(self):
        for bad in (
            {"gstin": "33ARYPB5059MIZ8"}, {"state": "Atlantis"}, {"phone": "abc"},
            {"email": "not-an-email"}, {"name": "   "}, {"payment_terms_days": 999},
        ):
            r = self.client.post("/api/customers/", payload(**bad), format="json")
            self.assertEqual(r.status_code, 400, bad)

    def test_state_is_required(self):
        r = self.client.post("/api/customers/", {"name": "No State"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_duplicate_name_rejected_per_company_only(self):
        self.create(name="Acme Works")
        r = self.client.post("/api/customers/", payload(name="ACME works"), format="json")
        self.assertEqual(r.status_code, 400)
        other = APIClient()
        other.force_authenticate(self.admin_b)
        self.assertEqual(other.post("/api/customers/", payload(name="Acme Works"), format="json").status_code, 201)

    def test_billing_staff_can_create_and_edit(self):
        self.client.force_authenticate(self.staff)
        c = self.create(name="Staff Made")
        r = self.client.patch(f"/api/customers/{c['id']}/", {"phone": "9876543210"}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_update_keeps_same_name_and_audits_without_pii(self):
        c = self.create(name="Keep Me", phone="9876543210")
        r = self.client.patch(f"/api/customers/{c['id']}/", {"name": "Keep Me", "phone": "9123456789"}, format="json")
        self.assertEqual(r.status_code, 200)
        log = AuditLog.objects.get(action="customer.updated")
        self.assertEqual(log.changes, {"phone": "changed"})

    def test_organization_isolation(self):
        c = self.create(name="Private")
        other = APIClient()
        other.force_authenticate(self.admin_b)
        self.assertEqual(other.get("/api/customers/").data["count"], 0)
        self.assertEqual(other.get(f"/api/customers/{c['id']}/").status_code, 404)
        self.assertEqual(other.patch(f"/api/customers/{c['id']}/", {"phone": "9876543210"}, format="json").status_code, 404)

    def test_archive_flow_and_permissions(self):
        c = self.create(name="To Archive")
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.post(f"/api/customers/{c['id']}/archive/").status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertTrue(self.client.post(f"/api/customers/{c['id']}/archive/").data["is_archived"])
        self.assertEqual(self.client.get("/api/customers/").data["count"], 0)
        self.assertEqual(self.client.get("/api/customers/?status=archived").data["count"], 1)
        self.assertEqual(self.client.get("/api/customers/?status=all").data["count"], 1)
        self.assertEqual(self.client.get(f"/api/customers/{c['id']}/").status_code, 200)
        self.assertFalse(self.client.post(f"/api/customers/{c['id']}/unarchive/").data["is_archived"])
        self.assertEqual(self.client.get("/api/customers/").data["count"], 1)

    def test_cannot_set_archived_through_patch(self):
        c = self.create(name="Sneaky")
        self.client.patch(f"/api/customers/{c['id']}/", {"is_archived": True}, format="json")
        self.assertEqual(self.client.get("/api/customers/").data["count"], 1)

    def test_search_filter_and_ordering(self):
        self.create(name="Bravo Tools", state="Karnataka")
        self.create(name="Alpha Castings", gstin=GSTIN_TN)
        self.assertEqual(self.client.get("/api/customers/?search=alpha").data["count"], 1)
        self.assertEqual(self.client.get(f"/api/customers/?search={GSTIN_TN}").data["count"], 1)
        self.assertEqual(self.client.get("/api/customers/?state=Karnataka").data["count"], 1)
        names = [c["name"] for c in self.client.get("/api/customers/?ordering=-name").data["results"]]
        self.assertEqual(names, ["Bravo Tools", "Alpha Castings"])

    def test_no_delete(self):
        c = self.create(name="Keep")
        self.assertEqual(self.client.delete(f"/api/customers/{c['id']}/").status_code, 405)
