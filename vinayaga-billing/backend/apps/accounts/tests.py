from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.company.models import CompanyProfile

PASSWORD = "Str0ng-pass-123"


def make_org(name="Org A"):
    return CompanyProfile.objects.create(name=name)


def make_user(org, email, role=User.Role.BILLING, **extra):
    return User.objects.create_user(email=email, password=PASSWORD, role=role, organization=org, **extra)


class LoginTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org = make_org()
        self.admin = make_user(self.org, "admin@a.test", User.Role.ADMIN)
        self.client = APIClient()

    def test_login_success_returns_profile(self):
        r = self.client.post("/api/auth/login/", {"email": "ADMIN@a.test", "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["email"], "admin@a.test")
        self.assertEqual(r.data["role"], "admin")
        self.assertNotIn("password", r.data)

    def test_wrong_password_rejected(self):
        r = self.client.post("/api/auth/login/", {"email": "admin@a.test", "password": "nope"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_inactive_user_rejected(self):
        self.admin.is_active = False
        self.admin.save()
        r = self.client.post("/api/auth/login/", {"email": "admin@a.test", "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_user_without_company_cannot_log_in(self):
        User.objects.create_user(email="nocompany@x.test", password=PASSWORD)
        r = self.client.post("/api/auth/login/", {"email": "nocompany@x.test", "password": PASSWORD}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_profile_requires_login(self):
        self.assertIn(self.client.get("/api/auth/profile/").status_code, (401, 403))

    def test_logout_ends_session(self):
        self.client.login(username="admin@a.test", password=PASSWORD)
        self.assertEqual(self.client.get("/api/auth/profile/").status_code, 200)
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.assertIn(self.client.get("/api/auth/profile/").status_code, (401, 403))


class PasswordChangeTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org = make_org()
        self.user = make_user(self.org, "staff@a.test")
        self.client = APIClient()
        self.client.login(username="staff@a.test", password=PASSWORD)

    def test_change_password(self):
        r = self.client.post(
            "/api/auth/password/change/",
            {"old_password": PASSWORD, "new_password": "Another-Str0ng-Pass"},
            format="json",
        )
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Another-Str0ng-Pass"))
        self.assertEqual(self.client.get("/api/auth/profile/").status_code, 200)  # still signed in
        log = AuditLog.objects.get(action="user.password_changed")
        self.assertNotIn("Another", str(log.changes) + log.summary)

    def test_wrong_current_password(self):
        r = self.client.post(
            "/api/auth/password/change/",
            {"old_password": "wrong", "new_password": "Another-Str0ng-Pass"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_weak_new_password_rejected(self):
        r = self.client.post(
            "/api/auth/password/change/", {"old_password": PASSWORD, "new_password": "12345"}, format="json"
        )
        self.assertEqual(r.status_code, 400)


class UserManagementTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org_a, self.org_b = make_org("Org A"), make_org("Org B")
        self.admin_a = make_user(self.org_a, "admin@a.test", User.Role.ADMIN)
        self.staff_a = make_user(self.org_a, "staff@a.test")
        self.admin_b = make_user(self.org_b, "admin@b.test", User.Role.ADMIN)
        self.client = APIClient()

    def test_billing_staff_cannot_list_users(self):
        self.client.force_authenticate(self.staff_a)
        self.assertEqual(self.client.get("/api/users/").status_code, 403)

    def test_admin_lists_only_own_company(self):
        self.client.force_authenticate(self.admin_a)
        emails = {u["email"] for u in self.client.get("/api/users/").data}
        self.assertEqual(emails, {"admin@a.test", "staff@a.test"})

    def test_admin_creates_user_in_own_company(self):
        self.client.force_authenticate(self.admin_a)
        r = self.client.post(
            "/api/users/",
            {"email": "New@A.test", "full_name": "New Person", "role": "billing", "password": "Another-Str0ng-Pass"},
            format="json",
        )
        self.assertEqual(r.status_code, 201)
        self.assertNotIn("password", r.data)
        user = User.objects.get(email="new@a.test")
        self.assertEqual(user.organization_id, self.org_a.id)
        self.assertTrue(AuditLog.objects.filter(action="user.created").exists())

    def test_duplicate_email_rejected_case_insensitive(self):
        self.client.force_authenticate(self.admin_a)
        r = self.client.post(
            "/api/users/",
            {"email": "STAFF@a.test", "role": "billing", "password": "Another-Str0ng-Pass"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_cannot_touch_other_company_user(self):
        self.client.force_authenticate(self.admin_b)
        r = self.client.patch(f"/api/users/{self.staff_a.id}/", {"is_active": False}, format="json")
        self.assertEqual(r.status_code, 404)

    def test_admin_cannot_deactivate_self(self):
        self.client.force_authenticate(self.admin_a)
        r = self.client.patch(f"/api/users/{self.admin_a.id}/", {"is_active": False}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_admin_can_deactivate_staff(self):
        self.client.force_authenticate(self.admin_a)
        r = self.client.patch(f"/api/users/{self.staff_a.id}/", {"is_active": False}, format="json")
        self.assertEqual(r.status_code, 200)
        self.staff_a.refresh_from_db()
        self.assertFalse(self.staff_a.is_active)

    def test_users_cannot_be_deleted(self):
        self.client.force_authenticate(self.admin_a)
        self.assertEqual(self.client.delete(f"/api/users/{self.staff_a.id}/").status_code, 405)
