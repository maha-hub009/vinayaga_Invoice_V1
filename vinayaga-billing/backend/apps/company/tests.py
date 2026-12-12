from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.company.models import CompanyProfile, NumberSequence
from apps.core.gst import gstin_checksum_char

PASSWORD = "Str0ng-pass-123"
GSTIN_1 = "33ARYPB5059M1Z8"
_g = "29ABCDE1234F1Z"
GSTIN_2 = _g + gstin_checksum_char(_g)


class CompanyApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org_a = CompanyProfile.objects.create(name="Org A", gstin=GSTIN_1, gstin_verified=True)
        self.org_b = CompanyProfile.objects.create(name="Org B")
        mk = User.objects.create_user
        self.admin = mk(email="admin@a.test", password=PASSWORD, role="admin", organization=self.org_a)
        self.staff = mk(email="staff@a.test", password=PASSWORD, role="billing", organization=self.org_a)
        self.admin_b = mk(email="admin@b.test", password=PASSWORD, role="admin", organization=self.org_b)
        self.client = APIClient()

    def test_requires_login(self):
        self.assertIn(self.client.get("/api/company/profile/").status_code, (401, 403))

    def test_billing_staff_can_read_but_not_edit(self):
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.get("/api/company/profile/").status_code, 200)
        r = self.client.patch("/api/company/profile/", {"name": "Hacked"}, format="json")
        self.assertEqual(r.status_code, 403)
        self.org_a.refresh_from_db()
        self.assertEqual(self.org_a.name, "Org A")

    def test_admin_updates_profile_and_it_is_audited(self):
        self.client.force_authenticate(self.admin)
        r = self.client.patch(
            "/api/company/profile/", {"phone": "9876543210", "pin_code": "641001"}, format="json"
        )
        self.assertEqual(r.status_code, 200)
        self.org_a.refresh_from_db()
        self.assertEqual(self.org_a.phone, "9876543210")
        log = AuditLog.objects.get(action="company.updated")
        self.assertEqual(log.organization_id, self.org_a.id)
        self.assertIn("phone", log.changes)

    def test_invalid_gstin_rejected(self):
        self.client.force_authenticate(self.admin)
        r = self.client.patch("/api/company/profile/", {"gstin": "33ARYPB5059MIZ8"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("gstin", r.data)

    def test_gstin_is_uppercased_and_change_resets_verified(self):
        self.client.force_authenticate(self.admin)
        r = self.client.patch("/api/company/profile/", {"gstin": GSTIN_2.lower()}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["gstin"], GSTIN_2)
        self.assertFalse(r.data["gstin_verified"])

    def test_unchanged_gstin_keeps_verified(self):
        self.client.force_authenticate(self.admin)
        r = self.client.patch("/api/company/profile/", {"gstin": GSTIN_1, "name": "Org A Ltd"}, format="json")
        self.assertTrue(r.data["gstin_verified"])

    def test_invalid_pin_state_and_terms(self):
        self.client.force_authenticate(self.admin)
        for payload in ({"pin_code": "12"}, {"state": "Atlantis"}, {"default_payment_terms_days": 999}):
            self.assertEqual(self.client.patch("/api/company/profile/", payload, format="json").status_code, 400)

    def test_each_user_sees_only_their_company(self):
        self.client.force_authenticate(self.admin_b)
        self.assertEqual(self.client.get("/api/company/profile/").data["name"], "Org B")

    def test_numbering_settings(self):
        self.client.force_authenticate(self.admin)
        r = self.client.get("/api/company/settings/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["preview"], "INV/0001")
        r = self.client.patch(
            "/api/company/settings/", {"prefix": "VEW", "fy_label": "2026-27", "next_number": 5}, format="json"
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["preview"], "VEW/2026-27/0005")
        self.assertEqual(NumberSequence.objects.filter(organization=self.org_a).count(), 1)

    def test_numbering_validation_and_permissions(self):
        self.client.force_authenticate(self.admin)
        for payload in ({"next_number": 0}, {"prefix": "BAD PREFIX!"}, {"fy_label": "2026"}, {"padding": 20}):
            self.assertEqual(self.client.patch("/api/company/settings/", payload, format="json").status_code, 400)
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.patch("/api/company/settings/", {"prefix": "X"}, format="json").status_code, 403)
