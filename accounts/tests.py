from django.test import TestCase, Client
from django.urls import reverse

from accounts.models import User
from accounts.permissions import permission_level, can_edit, FULL, READ, OWN
from mosques.models import Masjid, Membership


def make_masjid():
    return Masjid.objects.create(
        slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
        provinsi="Banten", status="aktif",
    )


class LoginAndAccessTestCase(TestCase):
    def setUp(self):
        self.sa = User.objects.create_superuser("admin@almasajid.my.id", "admin123", nama="Superadmin")
        self.masjid = make_masjid()
        self.admin = User.objects.create_user("admin.attau@almasajid.my.id", "admin123", nama="Admin At-Taubah")
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran="admin_dkm", status="aktif")
        self.bendahara = User.objects.create_user("bendahara.attau@almasajid.my.id", "admin123", nama="Bendahara DKM")
        Membership.objects.create(user=self.bendahara, masjid=self.masjid, peran="bendahara", status="aktif")

    def test_superadmin_can_open_platform_dashboard(self):
        c = Client()
        self.assertTrue(c.login(email="admin@almasajid.my.id", password="admin123"))
        r = c.get(reverse("platforms:dashboard"))
        self.assertEqual(r.status_code, 200)

    def test_admin_dkm_dashboard_masjid(self):
        c = Client()
        self.assertTrue(c.login(email="admin.attau@almasajid.my.id", password="admin123"))
        r = c.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        self.assertEqual(r.status_code, 200)

    def test_bendahara_can_open_finance_dashboard(self):
        c = Client()
        self.assertTrue(c.login(email="bendahara.attau@almasajid.my.id", password="admin123"))
        r = c.get(reverse("finance:dashboard"))
        self.assertEqual(r.status_code, 200)

    def test_bendahara_forbidden_from_ibadah_dashboard(self):
        c = Client()
        self.assertTrue(c.login(email="bendahara.attau@almasajid.my.id", password="admin123"))
        r = c.get(reverse("worship:dashboard"))
        self.assertEqual(r.status_code, 403)

    def test_bendahara_forbidden_from_platform_dashboard(self):
        c = Client()
        self.assertTrue(c.login(email="bendahara.attau@almasajid.my.id", password="admin123"))
        r = c.get(reverse("platforms:dashboard"))
        self.assertEqual(r.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        c = Client()
        for name in ("platforms:dashboard", "finance:dashboard", "worship:dashboard"):
            r = c.get(reverse(name))
            self.assertEqual(r.status_code, 302)
            self.assertIn("login", r.url)

    def test_wrong_password_rejected(self):
        c = Client()
        r = c.post(reverse("accounts:login"), {"email": "admin@almasajid.my.id", "password": "salah"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.wsgi_request.user.is_authenticated)


class PermissionMatrixTestCase(TestCase):
    def setUp(self):
        self.sa = User.objects.create_superuser("admin@almasajid.my.id", "admin123", nama="Superadmin")
        self.masjid = make_masjid()
        self.admin = User.objects.create_user("admin.attau@almasajid.my.id", "admin123", nama="Admin At-Taubah")
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran="admin_dkm", status="aktif")
        self.bendahara = User.objects.create_user("bendahara.attau@almasajid.my.id", "admin123", nama="Bendahara DKM")
        Membership.objects.create(user=self.bendahara, masjid=self.masjid, peran="bendahara", status="aktif")

    def test_platform_admin_full_everywhere(self):
        self.assertEqual(permission_level(self.sa, "finance.summary", self.masjid), FULL)
        self.assertEqual(permission_level(self.sa, "mosque.edit_profile", self.masjid), FULL)
        self.assertTrue(can_edit(self.sa, "worship.khutbah", self.masjid))

    def test_admin_dkm_full_finance_transactions(self):
        self.assertEqual(permission_level(self.admin, "finance.transactions", self.masjid), FULL)
        self.assertTrue(can_edit(self.admin, "finance.transactions", self.masjid))

    def test_bendahara_has_no_worship_schedule_access(self):
        self.assertIsNone(permission_level(self.bendahara, "worship.schedules", self.masjid))

    def test_bendahara_can_manage_transactions_and_reports(self):
        self.assertEqual(permission_level(self.bendahara, "finance.transactions", self.masjid), FULL)
        self.assertEqual(permission_level(self.bendahara, "finance.reports", self.masjid), FULL)

    def test_bendahara_read_only_announcements(self):
        self.assertEqual(permission_level(self.bendahara, "mosque.announcements", self.masjid), READ)
        self.assertFalse(can_edit(self.bendahara, "mosque.announcements", self.masjid))

    def test_non_member_has_no_permission(self):
        outsider = User.objects.create_user("luar@almasajid.my.id", "admin123", nama="Orang Luar")
        self.assertIsNone(permission_level(outsider, "finance.transactions", self.masjid))


class AccountSettingsTestCase(TestCase):
    def setUp(self):
        self.masjid = make_masjid()
        self.admin = User.objects.create_user("admin.attau@almasajid.my.id", "admin123", nama="Admin At-Taubah")
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran="admin_dkm", status="aktif")
        self.bendahara = User.objects.create_user("bendahara.attau@almasajid.my.id", "admin123", nama="Bendahara DKM")
        Membership.objects.create(user=self.bendahara, masjid=self.masjid, peran="bendahara", status="aktif")

    def test_account_subpages_render(self):
        self.client.login(email="admin.attau@almasajid.my.id", password="admin123")
        for name in ("accounts:account", "accounts:account_profile", "accounts:account_security", "accounts:account_settings", "accounts:account_about"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 200, name)

    def test_admin_can_update_mosque_coordinates(self):
        self.client.login(email="admin.attau@almasajid.my.id", password="admin123")
        r = self.client.post(reverse("accounts:account_settings"), {
            "lat": "-6.07140000", "lng": "105.91500000", "zona_waktu": "Asia/Jakarta",
            "telepon": "0254-123", "whatsapp": "0812", "email": "info@masjid.id",
        })
        self.assertEqual(r.status_code, 302)
        self.masjid.refresh_from_db()
        self.assertEqual(str(self.masjid.lat), "-6.07140000")

    def test_bendahara_cannot_open_mosque_settings(self):
        self.client.login(email="bendahara.attau@almasajid.my.id", password="admin123")
        r = self.client.get(reverse("accounts:account_settings"))
        self.assertEqual(r.status_code, 403)
