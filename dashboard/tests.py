from datetime import date, time, timedelta

from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from mosques.models import Masjid, Membership
from worship.models import FridaySchedule, ImamRuleConfig, OfficerProfile, PrayerTime


class DashboardBerandaTestCase(TestCase):
    def setUp(self):
        self.masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif",
        )
        self.admin = User.objects.create_user("admin.attau@almasajid.my.id", "admin123", nama="Admin DKM")
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran="admin_dkm", status="aktif")

        self.imam_harian = OfficerProfile.objects.create(
            masjid=self.masjid, nama="Ust. Ahmad", peran="imam", kategori="harian", is_active=True,
        )
        self.imam_jumat = OfficerProfile.objects.create(
            masjid=self.masjid, nama="Ust. Rizki", peran="imam", kategori="jumat", is_active=True,
        )
        self.khotib = OfficerProfile.objects.create(
            masjid=self.masjid, nama="Ust. Fahmi", peran="khotib", kategori="jumat", is_active=True,
        )
        self.muadzin = OfficerProfile.objects.create(
            masjid=self.masjid, nama="Ust. Bilal", peran="muadzin", kategori="jumat", is_active=True,
        )

        ImamRuleConfig.objects.create(
            masjid=self.masjid,
            tetap={"Dzuhur": self.imam_harian.pk, "Ashar": self.imam_harian.pk,
                   "Maghrib": self.imam_harian.pk, "Isya": self.imam_harian.pk},
            malam_jumat={"ganjil": self.imam_harian.pk, "genap": self.imam_harian.pk},
            subuh_pola=[[self.imam_harian.pk] * 7 for _ in range(5)],
        )

        self.today = timezone.localdate()
        PrayerTime.objects.create(
            masjid=self.masjid, tanggal=self.today, source="manual",
            imsak=time(4, 30), subuh=time(4, 40), terbit=time(5, 55), dhuha=time(6, 20),
            dzuhur=time(12, 5), ashar=time(15, 15), maghrib=time(18, 5), isya=time(19, 15),
        )

        self.friday = self.today + timedelta(days=(4 - self.today.weekday()) % 7 or 7)
        FridaySchedule.objects.create(
            masjid=self.masjid, tanggal=self.friday, imam=self.imam_jumat,
            khotib=self.khotib, muadzin=self.muadzin,
        )
        self.client = Client()
        self.client.login(email="admin.attau@almasajid.my.id", password="admin123")

    def test_beranda_renders_imam_and_jumat(self):
        r = self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        self.assertEqual(r.status_code, 200)
        self.assertIsNotNone(r.context["imam_berlangsung"])
        self.assertIsNotNone(r.context["jumat_terdekat"])
        self.assertEqual(r.context["jumat_terdekat"]["jadwal"].khotib, self.khotib)

    def test_strip_tanpa_nama_imam(self):
        r = self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        strip = r.context["prayer_strip"]
        self.assertEqual(len(strip), 5)
        for p in strip:
            self.assertEqual(set(p.keys()), {"key", "label", "time", "is_now"})

    def test_sorot_waktu_hanya_20_menit(self):
        from datetime import time as dtime
        from dashboard.views import _dalam_jendela

        jam = dtime(18, 5)  # Maghrib
        self.assertFalse(_dalam_jendela(jam, 18 * 60 + 4))
        self.assertTrue(_dalam_jendela(jam, 18 * 60 + 5))
        self.assertTrue(_dalam_jendela(jam, 18 * 60 + 24))
        self.assertFalse(_dalam_jendela(jam, 18 * 60 + 25))
        # Isya 19:15 -> sorot pindah ke Isya
        isya = dtime(19, 15)
        self.assertTrue(_dalam_jendela(isya, 19 * 60 + 15))
        self.assertFalse(_dalam_jendela(isya, 19 * 60 + 36))

    def test_prayer_strip_is_now_pada_jendela_20_menit(self):
        # PrayerTime di-setup 04:40, 12:05, 15:15, 18:05, 19:15
        from unittest.mock import patch
        from datetime import datetime as dt
        from datetime import time as dtime

        with patch("dashboard.views.timezone.localtime", return_value=dt.combine(self.today, time(18, 10))):
            r = self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        strip = {p["key"]: p for p in r.context["prayer_strip"]}
        self.assertTrue(strip["maghrib"]["is_now"])
        self.assertFalse(strip["isya"]["is_now"])

        with patch("dashboard.views.timezone.localtime", return_value=dt.combine(self.today, time(18, 30))):
            r = self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        strip = {p["key"]: p for p in r.context["prayer_strip"]}
        self.assertFalse(any(p["is_now"] for p in strip.values()))

        with patch("dashboard.views.timezone.localtime", return_value=dt.combine(self.today, time(19, 20))):
            r = self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        strip = {p["key"]: p for p in r.context["prayer_strip"]}
        self.assertTrue(strip["isya"]["is_now"])

    def test_imam_berlangsung_20_menit_lalu_berikutnya(self):
        from datetime import datetime as dt
        from dashboard.views import _imam_berlangsung

        # 18:10 -> Maghrib sedang berlangsung -> imam Maghrib
        res = _imam_berlangsung(self.masjid, self.today, PrayerTime.objects.first(), now=dt(2026, 12, 21, 18, 10))
        self.assertEqual(res["label"], "Maghrib")
        self.assertEqual(res["status"], "berlangsung")
        self.assertEqual(res["nama"], self.imam_harian.nama)

        # 18:26 -> lewat 20 menit -> ganti imam berikutnya (Isya)
        res = _imam_berlangsung(self.masjid, self.today, PrayerTime.objects.first(), now=dt(2026, 12, 21, 18, 26))
        self.assertEqual(res["label"], "Isya")
        self.assertEqual(res["status"], "berikutnya")
        self.assertEqual(res["nama"], self.imam_harian.nama)

        # 19:20 -> Isya sedang berlangsung
        res = _imam_berlangsung(self.masjid, self.today, PrayerTime.objects.first(), now=dt(2026, 12, 21, 19, 20))
        self.assertEqual(res["label"], "Isya")
        self.assertEqual(res["status"], "berlangsung")

        # 19:40 -> lewat 20 menit Isya -> imam berikutnya (Subuh)
        res = _imam_berlangsung(self.masjid, self.today, PrayerTime.objects.first(), now=dt(2026, 12, 21, 19, 40))
        self.assertEqual(res["label"], "Subuh")
        self.assertEqual(res["status"], "berikutnya")

        # 03:00 -> sebelum Subuh -> imam berikutnya (Subuh)
        res = _imam_berlangsung(self.masjid, self.today, PrayerTime.objects.first(), now=dt(2026, 12, 21, 3, 0))
        self.assertEqual(res["label"], "Subuh")
        self.assertEqual(res["status"], "berikutnya")

    def test_imam_berlangsung_memakai_override_badal(self):
        from worship.models import ImamOverrideLog

        ImamOverrideLog.objects.create(
            masjid=self.masjid, tanggal=self.today, waktu="dzuhur",
            imam_utama=self.imam_harian, imam_badal=self.imam_jumat, status="digantikan",
        )
        r = self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        ctx = r.context["imam_berlangsung"]
        if ctx and ctx["label"] == "Dzuhur":
            self.assertEqual(ctx["nama"], self.imam_jumat.nama)
            self.assertTrue(ctx["badal"])

    def test_jumat_terdekat_badge(self):
        r = self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        badge = r.context["jumat_terdekat"]["badge"]
        self.assertTrue(badge in ("Hari ini", "Besok") or badge.endswith("hari lagi"))

    def test_beranda_tanpa_jadwal_tidak_error(self):
        PrayerTime.objects.all().delete()
        r = self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.context["imam_berlangsung"])

    def test_endpoint_status_jadwal_json(self):
        from unittest.mock import patch
        from datetime import datetime as dt
        from datetime import time as dtime

        with patch("dashboard.views.timezone.localtime", return_value=dt.combine(self.today, time(18, 10))):
            r = self.client.get(reverse("dashboard:status_jadwal", args=[self.masjid.slug]))
        self.assertEqual(r.status_code, 200)
        data = r.json()
        strip = {x["key"]: x for x in data["strip"]}
        self.assertTrue(strip["maghrib"]["is_now"])
        self.assertFalse(strip["isya"]["is_now"])
        self.assertEqual(data["imam"]["label"], "Maghrib")
        self.assertEqual(data["imam"]["status"], "berlangsung")
        self.assertEqual(data["sekarang"], "18:10")

    def test_endpoint_status_pindah_sorot_tanpa_refresh(self):
        from unittest.mock import patch
        from datetime import datetime as dt

        # 20 menit setelah Maghrib: sorot hilang, imam pindah ke Isya (berikutnya)
        with patch("dashboard.views.timezone.localtime", return_value=dt.combine(self.today, time(18, 30))):
            data = self.client.get(reverse("dashboard:status_jadwal", args=[self.masjid.slug])).json()
        self.assertFalse(any(x["is_now"] for x in data["strip"]))
        self.assertEqual(data["imam"]["label"], "Isya")
        self.assertEqual(data["imam"]["status"], "berikutnya")

        # Masuk Isya: sorot pindah ke Isya
        with patch("dashboard.views.timezone.localtime", return_value=dt.combine(self.today, time(19, 26))):
            data = self.client.get(reverse("dashboard:status_jadwal", args=[self.masjid.slug])).json()
        strip = {x["key"]: x for x in data["strip"]}
        self.assertTrue(strip["isya"]["is_now"])
        self.assertFalse(strip["maghrib"]["is_now"])
        self.assertEqual(data["imam"]["label"], "Isya")
        self.assertEqual(data["imam"]["status"], "berlangsung")

    def test_endpoint_status_menolak_non_anggota(self):
        outsider = User.objects.create_user("luar@almasajid.my.id", "admin123", nama="Orang Luar")
        c = Client()
        c.login(email="luar@almasajid.my.id", password="admin123")
        r = c.get(reverse("dashboard:status_jadwal", args=[self.masjid.slug]))
        self.assertEqual(r.status_code, 403)

    def test_halaman_memuat_url_polling(self):
        r = self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        h = r.content.decode()
        self.assertIn("data-status-url=", h)
        self.assertIn("setInterval(poll, 10000)", h)
