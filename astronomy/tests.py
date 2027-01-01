from unittest import mock

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from astronomy import falak_client
from astronomy.models import AstronomySetting, ObservationSite
from mosques.models import Masjid, Membership


class AstronomyAppTests(TestCase):
    def setUp(self):
        self.masjid = Masjid.objects.create(
            nama="Masjid Uji", slug="masjid-uji",
            lat=-6.12, lng=106.15, kota="Serang",
        )
        self.user = User.objects.create_user(
            email="uji@almasajid.my.id", password="x", nama="Uji",
        )
        Membership.objects.create(user=self.user, masjid=self.masjid, peran="takmir", status="aktif")
        self.client.force_login(self.user)

    def test_sites_seeded(self):
        self.assertGreaterEqual(ObservationSite.objects.count(), 50)

    def test_dashboard_render(self):
        r = self.client.get(reverse("astronomy:dashboard"))
        self.assertEqual(r.status_code, 200)

    def test_kiblat_render(self):
        r = self.client.get(reverse("astronomy:kiblat"))
        self.assertEqual(r.status_code, 200)

    def test_hisab_render(self):
        r = self.client.get(reverse("astronomy:hisab"))
        self.assertEqual(r.status_code, 200)

    def test_pengaturan_simpan(self):
        site = ObservationSite.objects.first()
        r = self.client.post(reverse("astronomy:pengaturan"), {
            "titik_observasi": site.pk, "suhu_c": "28", "tekanan_mbar": "1005",
            "isbat_adjustment": "1",
        })
        self.assertEqual(r.status_code, 200)
        s = AstronomySetting.objects.get(masjid=self.masjid)
        self.assertEqual(s.titik_observasi_id, site.pk)
        self.assertEqual(float(s.suhu_c), 28.0)

    def test_pengaturan_tidak_memuat_jadwal_sholat(self):
        # Sudut Subuh/Isya dipindah ke ibadah/pengaturan.
        r = self.client.get(reverse("astronomy:pengaturan"))
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("Sudut Subuh", r.content.decode())

    def test_gerhana_render_offline_aman(self):
        with mock.patch.object(falak_client, "is_configured", return_value=False):
            r = self.client.get(reverse("astronomy:gerhana"))
            self.assertEqual(r.status_code, 200)
