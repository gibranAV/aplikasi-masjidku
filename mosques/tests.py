from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from mosques.models import Masjid, Membership


class RegistrasiAkunTests(TestCase):
    """Aturan: pengurus/petugas dibuat superadmin; jamaah daftar mandiri read-only."""

    def setUp(self):
        self.masjid = Masjid.objects.create(nama="Masjid Uji", slug="masjid-uji", status="aktif")
        self.superadmin = User.objects.create_superuser("admin@platform.id", "admin123", nama="Superadmin")
        self.admin = User.objects.create_user(email="admin@uji.id", password="pass12345", nama="Admin Uji")
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran=Role.ADMIN_DKM, status="aktif", undangan_diterima=True)

    def test_admin_dkm_tidak_bisa_mengundang(self):
        self.client.force_login(self.admin)
        resp = self.client.post(
            reverse("mosques:members", args=[self.masjid.slug]),
            {"action": "invite", "nama": "Bendahara Uji", "email": "bendahara@uji.id", "peran": "bendahara"},
        )
        self.assertIn(resp.status_code, (200, 302))
        self.assertFalse(User.objects.filter(email="bendahara@uji.id").exists())
        self.assertEqual(self.masjid.anggota.count(), 1)

    def test_url_undangan_sudah_tidak_ada(self):
        from django.urls import NoReverseMatch
        with self.assertRaises(NoReverseMatch):
            reverse("accounts:invitation_accept", args=["00000000-0000-0000-0000-000000000000"])

    def test_jamaah_daftar_mandiri_read_only(self):
        resp = self.client.post(reverse("accounts:register"), {
            "nama": "Jamaah Baru", "email": "jamaah@uji.id", "masjid": self.masjid.pk,
            "password1": "SandiKuat123!", "password2": "SandiKuat123!",
        })
        self.assertEqual(resp.status_code, 302)
        user = User.objects.get(email="jamaah@uji.id")
        membership = Membership.objects.get(user=user, masjid=self.masjid)
        self.assertEqual(membership.peran, Role.JAMAAH)
        self.assertEqual(membership.status, "aktif")
        self.assertTrue(membership.undangan_diterima)

    def test_jamaah_tidak_bisa_akses_menu_fatal(self):
        user = User.objects.create_user("jamaah@uji.id", "SandiKuat123!", nama="Jamaah")
        Membership.objects.create(user=user, masjid=self.masjid, peran=Role.JAMAAH, status="aktif", undangan_diterima=True)
        self.client.force_login(user)
        h = self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug])).content.decode()
        # menu fatal tidak tampil di beranda
        self.assertNotIn("Manajemen Pengurus", h)
        self.assertNotIn("/keuangan/", h)
        # aksi fatal ditolak server
        for url in [reverse("worship:officers"), reverse("mosques:members", args=[self.masjid.slug]),
                    reverse("mosques:archive", args=[self.masjid.slug]), reverse("mosques:units", args=[self.masjid.slug])]:
            r = self.client.get(url)
            self.assertIn(r.status_code, (403, 302), url)

    def test_jamaah_bisa_baca_menu_non_fatal(self):
        user = User.objects.create_user("jamaah@uji.id", "SandiKuat123!", nama="Jamaah")
        Membership.objects.create(user=user, masjid=self.masjid, peran=Role.JAMAAH, status="aktif", undangan_diterima=True)
        self.client.force_login(user)
        for name in ["worship:jadwal_list", "worship:khutbah_list", "worship:kajian_list", "worship:imam"]:
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 200, name)
            if name == "worship:imam":
                self.assertIn("Hanya dapat dilihat", r.content.decode())

    def test_jamaah_tidak_bisa_tambah_data_di_menu_read(self):
        user = User.objects.create_user("jamaah@uji.id", "SandiKuat123!", nama="Jamaah")
        Membership.objects.create(user=user, masjid=self.masjid, peran=Role.JAMAAH, status="aktif", undangan_diterima=True)
        self.client.force_login(user)
        for name in ["worship:khutbah_add", "worship:kajian_add", "worship:jadwal_refresh"]:
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 403, name)

    def test_superadmin_buat_akun_staf_dengan_password(self):
        self.client.force_login(self.superadmin)
        resp = self.client.post(reverse("platforms:user_create"), {
            "nama": "Bendahara Baru", "email": "bendahara@uji.id", "masjid": self.masjid.pk,
            "peran": Role.BENDAHARA, "password1": "SandiKuat123!", "password2": "SandiKuat123!", "is_active": "on",
        })
        self.assertEqual(resp.status_code, 302)
        user = User.objects.get(email="bendahara@uji.id")
        self.assertTrue(user.check_password("SandiKuat123!"))
        self.assertTrue(user.is_active)
        m = Membership.objects.get(user=user, masjid=self.masjid)
        self.assertEqual(m.peran, Role.BENDAHARA)
        self.assertTrue(m.undangan_diterima)

    def test_superadmin_reset_password_dan_toggle(self):
        target = User.objects.create_user("bendahara@uji.id", "Lama12345!", nama="Bendahara")
        Membership.objects.create(user=target, masjid=self.masjid, peran=Role.BENDAHARA, status="aktif", undangan_diterima=True)
        self.client.force_login(self.superadmin)
        resp = self.client.post(reverse("platforms:user_set_password", args=[target.pk]), {"password": "BaruKuat123!"})
        self.assertEqual(resp.status_code, 302)
        target.refresh_from_db()
        self.assertTrue(target.check_password("BaruKuat123!"))
        resp = self.client.post(reverse("platforms:user_toggle", args=[target.pk]))
        self.assertEqual(resp.status_code, 302)
        target.refresh_from_db()
        self.assertFalse(target.is_active)

    def test_hanya_superadmin_yang_bisa_buat_akun(self):
        self.client.force_login(self.admin)
        resp = self.client.post(reverse("platforms:user_create"), {"nama": "X", "email": "x@uji.id", "password1": "SandiKuat123!", "password2": "SandiKuat123!"})
        self.assertEqual(resp.status_code, 403)
        self.assertFalse(User.objects.filter(email="x@uji.id").exists())

    def test_bukan_jamaah_tidak_bisa_daftar_mandiri_paksa_peran(self):
        # Form hanya menyediakan masjid & data; peran selalu jamaah (tidak ada input peran)
        resp = self.client.post(reverse("accounts:register"), {
            "nama": "Nakal", "email": "nakal@uji.id", "masjid": self.masjid.pk,
            "peran": Role.ADMIN_DKM,
            "password1": "SandiKuat123!", "password2": "SandiKuat123!",
        })
        self.assertEqual(resp.status_code, 302)
        user = User.objects.get(email="nakal@uji.id")
        self.assertEqual(Membership.objects.get(user=user).peran, Role.JAMAAH)
