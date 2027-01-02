from datetime import datetime
from unittest import mock, skipUnless

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from astronomy import falak_client, falak_local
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

    def test_pratinjau_desain_hilal(self):
        for versi in (1, 2, 3):
            r = self.client.get(reverse("astronomy:hisab_desain", args=[versi]))
            self.assertEqual(r.status_code, 200)

    @skipUnless(falak_local.available(), "Skyfield/ephemeris tidak tersedia")
    def test_gerhana_2027_mendekati_nasa(self):
        # Katalog NASA GSFC mencantumkan waktu TD dengan delta-T 76 detik untuk 2027,
        # jadi pembanding UTC = TD - 76 detik.
        kasus = {
            "2027-02-20": {
                "awal": ("2027-02-20T21:12:20+00:00", 180),
                "puncak": ("2027-02-20T23:12:50+00:00", 30),
                "akhir": ("2027-02-21T01:13:20+00:00", 180),
            },
            "2027-07-18": {
                "awal": ("2027-07-18T15:56:59+00:00", 180),
                "puncak": ("2027-07-18T16:02:53+00:00", 30),
                "akhir": ("2027-07-18T16:08:47+00:00", 180),
            },
            "2027-08-17": {
                "awal": ("2027-08-17T05:24:25+00:00", 180),
                "puncak": ("2027-08-17T07:13:43+00:00", 30),
                "akhir": ("2027-08-17T09:03:01+00:00", 180),
            },
        }
        hasil = {g["puncak"].date().isoformat(): g for g in falak_local.gerhana_bulan(2027)}
        self.assertEqual(set(hasil), set(kasus))
        for tanggal, harapan in kasus.items():
            gerhana = hasil[tanggal]
            self.assertEqual(gerhana["jenis"], "penumbral")
            for field, (iso, toleransi) in harapan.items():
                selisih = abs((gerhana[field] - datetime.fromisoformat(iso)).total_seconds())
                self.assertLessEqual(
                    selisih, toleransi,
                    f"{tanggal} {field}: selisih {selisih:.0f} detik (maks {toleransi})",
                )

    def test_ijtima_diformat_lengkap(self):
        from astronomy.views import _render_hilal

        res = {
            "ijtima_terdekat": {
                "lokal": "2027-01-07T04:30:00+07:00",
                "utc": "2027-01-06T21:30:00Z",
            },
            "posisi_bulan": {"altitude_hakiki_deg": 4.2},
            "elongasi": {"geosentris_deg": 7.1},
            "mabims": {},
        }
        data = _render_hilal(res, None, None)
        self.assertEqual(
            (data["ijtima"].day, data["ijtima"].hour, data["ijtima"].minute), (7, 4, 30)
        )
        self.assertEqual((data["ijtima_utc"].day, data["ijtima_utc"].hour), (6, 21))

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
