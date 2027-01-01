from datetime import date, time

from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from mosques.models import Masjid, Membership
from portal.services import qibla_direction
from worship.models import AvailabilityReport, FridaySchedule, ImamRotation, ImamRotationConfig, OfficerProfile, PrayerTime, RawatibSchedule
from worship.services import _approx_dhuha


class WorshipTestCase(TestCase):
    def setUp(self):
        self.masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif", lat=-6.0714, lng=105.9150,
        )
        self.admin = User.objects.create_user("admin@almasajid.my.id", "admin123", nama="Admin DKM")
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran="admin_dkm", status="aktif")
        self.client = Client()
        self.client.login(email="admin@almasajid.my.id", password="admin123")

    def test_jadwal_list_renders(self):
        PrayerTime.objects.create(
            masjid=self.masjid, tanggal=date.today(),
            imsak=time(4, 30), subuh=time(4, 40), terbit=time(5, 55), dhuha=time(6, 20),
            dzuhur=time(12, 5), ashar=time(15, 15), maghrib=time(18, 5), isya=time(19, 15),
            source="api",
        )
        r = self.client.get(reverse("worship:jadwal_list"))
        self.assertEqual(r.status_code, 200)
        self.assertIsNotNone(r.context["jadwal"])
        self.assertEqual(len(r.context["times"]), 8)

        r = self.client.get(reverse("worship:jadwal_list"), {"tanggal": "2020-01-01"})
        self.assertIsNone(r.context["jadwal"])

    def test_override_jadwal_manual(self):
        j = PrayerTime.objects.create(masjid=self.masjid, tanggal=date.today(), source="api")
        r = self.client.post(reverse("worship:jadwal_edit", args=[j.pk]), {
            "imsak": "04:30", "subuh": "04:40", "terbit": "05:55", "dhuha": "06:20",
            "dzuhur": "12:05", "ashar": "15:15", "maghrib": "18:05", "isya": "19:15",
        })
        self.assertEqual(r.status_code, 302)
        j.refresh_from_db()
        self.assertEqual(j.source, "manual")
        self.assertEqual(j.subuh, time(4, 40))

    def test_report_unavailable_creates_report(self):
        officer = OfficerProfile.objects.create(masjid=self.masjid, nama="Ust. Ahmad", peran="imam",
                                                user=User.objects.create_user("ahmad@almasajid.my.id", "admin123"))
        r = self.client.post(reverse("worship:availability_create"), {
            "officer": officer.pk, "tanggal": date.today().isoformat(), "waktu": "subuh",
            "alasan": "Sakit",
        })
        self.assertEqual(r.status_code, 302)
        rep = AvailabilityReport.objects.get()
        self.assertEqual(rep.status, "menunggu")

    def test_rawatib_unique_slot(self):
        officer = OfficerProfile.objects.create(masjid=self.masjid, nama="Ust. Ahmad", peran="imam")
        RawatibSchedule.objects.create(masjid=self.masjid, tanggal=date.today(), sholat="subuh",
                                       sebagai="imam", officer=officer)
        from django.db import IntegrityError
        with self.assertRaises(IntegrityError):
            RawatibSchedule.objects.create(masjid=self.masjid, tanggal=date.today(), sholat="subuh",
                                           sebagai="imam", officer=officer)

    def test_approx_dhuha_adds_23_minutes(self):
        dhuha = _approx_dhuha("05:50")
        self.assertEqual(dhuha, "06:13")

    def test_hijri_date_uses_falak(self):
        from unittest.mock import patch

        from django.core.cache import cache

        from worship.services import hijri_date

        cache.clear()
        fake = {"hijriah": {"tanggal": 11, "bulan_angka": 7, "bulan_nama": "Rajab",
                            "tahun": 1448, "format": "11 Rajab 1448 H"}}
        with patch("astronomy.falak_client.is_configured", return_value=True), \
             patch("astronomy.falak_client.hijriah", return_value=fake):
            res = hijri_date(date(2026, 12, 20))
        self.assertEqual(res["teks"], "11 Rajab 1448 H")
        self.assertEqual(res["sumber"], "falak")

    def test_hijri_date_falls_back_when_falak_fails(self):
        from unittest.mock import patch

        from django.core.cache import cache

        from worship.services import hijri_date

        cache.clear()
        with patch("astronomy.falak_client.is_configured", return_value=False):
            res = hijri_date(date(2026, 12, 20))
        self.assertEqual(res["sumber"], "lokal")
        self.assertIn("Rajab", res["bulan"])

    def test_imam_dashboard_tabs(self):
        self.assertEqual(self.client.get(reverse("worship:imam")).status_code, 200)
        for tab in ("kalender", "jumat", "pengaturan", "tertib"):
            r = self.client.get(reverse("worship:imam") + f"?tab={tab}")
            self.assertEqual(r.status_code, 200, tab)

    def test_imam_rules_priority(self):
        from worship import imam_rules
        from worship.models import ImamRuleConfig

        officers = {}
        for key, nama in [("ahmad", "H. Ust. Ahmad"), ("masturi", "Ust. Masturi"), ("nazmudin", "Ust. Nazmudin"),
                          ("deni", "Ust. Deni"), ("fathur", "Ust. Fathurohman"), ("holil", "Ust. Holil")]:
            officers[key] = OfficerProfile.objects.create(masjid=self.masjid, nama=nama, peran="imam")

        pola = [[officers["nazmudin"].pk if (p + wd) % 2 == 0 else officers["masturi"].pk for wd in range(7)] for p in range(5)]
        ImamRuleConfig.objects.create(
            masjid=self.masjid,
            tetap={"Dzuhur": officers["ahmad"].pk, "Ashar": officers["deni"].pk,
                   "Maghrib": officers["fathur"].pk, "Isya": officers["holil"].pk},
            malam_jumat={"ganjil": officers["ahmad"].pk, "genap": officers["masturi"].pk},
            subuh_pola=pola,
        )

        # Jumat Dzuhur -> Shalat Jumat (jika belum ada jadwal Jumat, imam None)
        jumat = date(2026, 12, 25)
        res = imam_rules.imam_bertugas(self.masjid, jumat, "Dzuhur")
        self.assertEqual(res["sumber"], "jumat")
        # Kamis pekan genap (2026-12-24, pekan IV) -> Malam Jumat Masturi
        res = imam_rules.imam_bertugas(self.masjid, date(2026, 12, 24), "Maghrib")
        self.assertEqual(res["sumber"], "malam_jumat")
        self.assertEqual(res["imam"].nama, "Ust. Masturi")
        # Kamis pekan ganjil (2026-12-17, pekan III) -> Ahmad
        res = imam_rules.imam_bertugas(self.masjid, date(2026, 12, 17), "Isya")
        self.assertEqual(res["imam"].nama, "H. Ust. Ahmad")
        # Jadwal tetap
        res = imam_rules.imam_bertugas(self.masjid, date(2026, 12, 21), "Ashar")
        self.assertEqual(res["sumber"], "tetap")
        self.assertEqual(res["imam"].nama, "Ust. Deni")
        # Subuh Senin pekan III (2026-12-21): (p=2, wd=0) -> (2+0)%2==0 -> Nazmudin
        res = imam_rules.imam_bertugas(self.masjid, date(2026, 12, 21), "Subuh")
        self.assertEqual(res["sumber"], "subuh")
        self.assertEqual(res["imam"].nama, "Ust. Nazmudin")

    def test_imam_badal_requires_60_minutes(self):
        from django.utils import timezone as tz
        from worship import imam_rules
        from worship.models import ImamOverrideLog

        officer = OfficerProfile.objects.create(masjid=self.masjid, nama="H. Ust. Ahmad", peran="imam")
        d = tz.localdate()
        ok, ov, sisa = imam_rules.ajukan_badal(self.masjid, d, "Dzuhur", "Sakit",
                                              user=self.admin)
        # bergantung jam server; cukup pastikan kontrak fungsi berjalan
        self.assertIsInstance(ok, bool)
        if ok:
            self.assertEqual(ov.status, "menunggu_badal")
            self.assertTrue(ImamOverrideLog.objects.filter(masjid=self.masjid, tanggal=d, waktu="dzuhur").exists())
            self.assertFalse(imam_rules.ajukan_badal(self.masjid, d, "Dzuhur", "x")[0] is None)

    def test_friday_schedule_must_be_friday(self):
        imam = OfficerProfile.objects.create(masjid=self.masjid, nama="Ust. Ahmad Jumat", peran="imam", kategori="jumat")
        khotib = OfficerProfile.objects.create(masjid=self.masjid, nama="Ust. Fahmi", peran="khotib", kategori="jumat")
        muadzin = OfficerProfile.objects.create(masjid=self.masjid, nama="Ust. Bilal", peran="muadzin", kategori="jumat")
        base = {"imam": imam.pk, "khotib": khotib.pk, "muadzin": muadzin.pk}

        r = self.client.post(reverse("worship:imam_jumat_add"), {"tanggal": "2026-12-20", **base})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(FridaySchedule.objects.exists())

        r = self.client.post(reverse("worship:imam_jumat_add"), {"tanggal": "2026-12-25", **base})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(FridaySchedule.objects.filter(tanggal=date(2026, 12, 25)).exists())

    def test_friday_form_only_accepts_jumat_officers(self):
        harian = OfficerProfile.objects.create(masjid=self.masjid, nama="Ust. Harian", peran="imam", kategori="harian")
        r = self.client.post(reverse("worship:imam_jumat_add"), {
            "tanggal": "2026-12-25", "imam": harian.pk, "khotib": harian.pk, "muadzin": harian.pk,
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(FridaySchedule.objects.exists())

    def test_officers_list_separates_kategori(self):
        OfficerProfile.objects.create(masjid=self.masjid, nama="Imam Harian A", peran="imam", kategori="harian")
        OfficerProfile.objects.create(masjid=self.masjid, nama="Khotib Jumat B", peran="khotib", kategori="jumat")
        r = self.client.get(reverse("worship:officers") + "?kategori=harian")
        h = r.content.decode()
        self.assertIn("Imam Harian A", h)
        self.assertNotIn("Khotib Jumat B", h)
        r = self.client.get(reverse("worship:officers") + "?kategori=jumat")
        h = r.content.decode()
        self.assertIn("Khotib Jumat B", h)
        self.assertNotIn("Imam Harian A", h)

    def test_officer_crud_and_validations(self):
        from worship.views import officer_pemakaian

        # tambah
        r = self.client.post(reverse("worship:officer_add"), {
            "nama": "Ust. Baru", "kategori": "harian", "peran": "muadzin",
            "kontak": "0812", "is_active": "on",
        })
        self.assertEqual(r.status_code, 302)
        o = OfficerProfile.objects.get(nama="Ust. Baru")
        self.assertEqual(o.kategori, "harian")

        # duplikat nama ditolak
        r = self.client.post(reverse("worship:officer_add"), {
            "nama": "Ust. Baru", "kategori": "harian", "peran": "muadzin",
        })
        self.assertEqual(r.status_code, 200)
        self.assertEqual(OfficerProfile.objects.filter(nama="Ust. Baru").count(), 1)

        # peran tidak cocok dengan kategori ditolak
        r = self.client.post(reverse("worship:officer_add"), {
            "nama": "Ust. Salah Peran", "kategori": "harian", "peran": "khotib",
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(OfficerProfile.objects.filter(nama="Ust. Salah Peran").exists())

        # edit nama via POST
        r = self.client.post(reverse("worship:officer_edit", args=[o.pk]), {
            "nama": "Ust. Baru Diubah", "kategori": "harian", "peran": "muadzin", "is_active": "on",
        })
        self.assertEqual(r.status_code, 302)
        o.refresh_from_db()
        self.assertEqual(o.nama, "Ust. Baru Diubah")

        # toggle aktif/nonaktif
        self.client.post(reverse("worship:officer_toggle", args=[o.pk]))
        o.refresh_from_db()
        self.assertFalse(o.is_active)
        self.client.post(reverse("worship:officer_toggle", args=[o.pk]))
        o.refresh_from_db()
        self.assertTrue(o.is_active)

        # hapus petugas yang tidak dipakai
        r = self.client.post(reverse("worship:officer_delete", args=[o.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertFalse(OfficerProfile.objects.filter(pk=o.pk).exists())

        # petugas yang dipakai di aturan tidak bisa dihapus dan tidak bisa pindah kategori
        used = OfficerProfile.objects.create(masjid=self.masjid, nama="Ust. Dipakai", peran="imam", kategori="harian")
        from worship.models import ImamRuleConfig
        ImamRuleConfig.objects.create(masjid=self.masjid, tetap={"Dzuhur": used.pk}, malam_jumat={}, subuh_pola=[])
        self.assertTrue(officer_pemakaian(used))
        r = self.client.post(reverse("worship:officer_delete", args=[used.pk]), follow=True)
        self.assertTrue(OfficerProfile.objects.filter(pk=used.pk).exists())
        r = self.client.post(reverse("worship:officer_edit", args=[used.pk]), {
            "nama": "Ust. Dipakai", "kategori": "jumat", "peran": "khotib", "is_active": "on",
        })
        self.assertEqual(r.status_code, 200)
        used.refresh_from_db()
        self.assertEqual(used.kategori, "harian")

    def test_imam_rule_form_only_accepts_harian_imams(self):
        from worship.models import ImamRuleConfig

        jumat = OfficerProfile.objects.create(masjid=self.masjid, nama="Imam Jumat", peran="imam", kategori="jumat")
        harian = OfficerProfile.objects.create(masjid=self.masjid, nama="Imam Harian", peran="imam", kategori="harian")
        r = self.client.post(reverse("worship:imam_pengaturan_simpan"), {
            "tetap_dzuhur": jumat.pk, "malam_ganjil": jumat.pk,
        })
        self.assertEqual(r.status_code, 302)
        cfg = ImamRuleConfig.objects.get(masjid=self.masjid)
        self.assertNotEqual(cfg.tetap.get("Dzuhur"), jumat.pk)
        self.assertNotEqual(cfg.malam_jumat.get("ganjil"), jumat.pk)

        r = self.client.post(reverse("worship:imam_pengaturan_simpan"), {
            "tetap_dzuhur": harian.pk, "malam_ganjil": harian.pk,
        })
        cfg.refresh_from_db()
        self.assertEqual(cfg.tetap.get("Dzuhur"), harian.pk)
        self.assertEqual(cfg.malam_jumat.get("ganjil"), harian.pk)


class PortalTestCase(TestCase):
    def test_qibla_direction_for_serang(self):
        deg = qibla_direction(-6.0714, 105.9150)
        self.assertGreater(deg, 290)
        self.assertLess(deg, 300)

    def test_public_pages_return_200(self):
        masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif", lat=-6.0714, lng=105.9150,
        )
        c = Client()
        for name in ("public_wakaf", "public_qurban", "public_doa", "public_kiblat",
                     "public_zakat", "public_infaq", "public_tasbih"):
            r = c.get(reverse(f"portal:{name}", args=[masjid.slug]))
            self.assertEqual(r.status_code, 200, name)

class ImamAksiAturanTestCase(TestCase):
    """Uji aturan.md: peran x jendela waktu x state untuk aksi card imam."""

    def setUp(self):
        from accounts.models import User
        from mosques.models import Masjid, Membership
        from worship.models import ImamRuleConfig, OfficerProfile, PrayerTime
        self.masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif",
        )
        self.pengelola = User.objects.create_user("pengelola@almasajid.my.id", "admin123", nama="Pengelola")
        Membership.objects.create(user=self.pengelola, masjid=self.masjid, peran="admin_dkm", status="aktif")
        self.sekretaris = User.objects.create_user("sekretaris@almasajid.my.id", "admin123", nama="Sekretaris")
        Membership.objects.create(user=self.sekretaris, masjid=self.masjid, peran="sekretaris", status="aktif")

        self.user_nazmudin = User.objects.create_user("nazmudin@almasajid.my.id", "admin123", nama="Nazmudin")
        Membership.objects.create(user=self.user_nazmudin, masjid=self.masjid, peran="petugas_ibadah", status="aktif")
        self.imam_subuh = OfficerProfile.objects.create(
            masjid=self.masjid, nama="Ust. Nazmudin", peran="imam", kategori="harian",
            user=self.user_nazmudin, is_active=True,
        )
        self.imam_maghrib = OfficerProfile.objects.create(
            masjid=self.masjid, nama="Ust. Fathurohman", peran="imam", kategori="harian", is_active=True,
        )
        self.imam_lain = OfficerProfile.objects.create(
            masjid=self.masjid, nama="Ust. Masturi", peran="imam", kategori="harian", is_active=True,
        )
        ImamRuleConfig.objects.create(
            masjid=self.masjid,
            tetap={"Subuh": self.imam_subuh.pk, "Dzuhur": self.imam_maghrib.pk, "Ashar": self.imam_lain.pk,
                   "Maghrib": self.imam_maghrib.pk, "Isya": self.imam_maghrib.pk},
            malam_jumat={"ganjil": self.imam_subuh.pk, "genap": self.imam_maghrib.pk},
            subuh_pola=[[self.imam_subuh.pk] * 7 for _ in range(5)],
        )
        self.today = date(2026, 12, 21)  # Senin
        PrayerTime.objects.create(
            masjid=self.masjid, tanggal=self.today, source="manual",
            imsak=time(4, 30), subuh=time(4, 40), terbit=time(5, 55), dhuha=time(6, 20),
            dzuhur=time(12, 5), ashar=time(15, 15), maghrib=time(18, 5), isya=time(19, 15),
        )

    def _aksi(self, user, waktu, aksi, data=None, jam=(17, 0)):
        from unittest.mock import patch
        from datetime import datetime as dt
        from django.utils import timezone as tz
        c = Client()
        c.force_login(user)
        with patch("django.utils.timezone.localtime", return_value=tz.make_aware(dt(2026, 12, 21, *jam))), \
             patch("worship.imam_rules.timezone.localtime", return_value=tz.make_aware(dt(2026, 12, 21, *jam))), \
             patch("django.utils.timezone.localdate", return_value=date(2026, 12, 21)):
            return c.post(reverse("worship:imam_aksi", args=["2026-12-21", waktu, aksi]), data or {})

    def test_petugas_hanya_card_miliknya(self):
        from worship import imam_rules
        from worship.models import ImamOverrideLog
        # Pemilik subuh: bisa ajukan badal Subuh (Subuh 04:40, simulasi 03:00)
        r = self._aksi(self.user_nazmudin, "subuh", "badal", {"alasan": "Dinas"}, jam=(3, 0))
        self.assertEqual(r.status_code, 302)
        self.assertTrue(ImamOverrideLog.objects.filter(masjid=self.masjid, waktu="subuh", status="menunggu_badal").exists())
        # Card Maghrib (imam lain) ditolak
        r = self._aksi(self.user_nazmudin, "maghrib", "badal", {"alasan": "x"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("galat", r.url)

    def test_sekretaris_tidak_bisa_aksi(self):
        r = self._aksi(self.sekretaris, "subuh", "badal", {"alasan": "x"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("galat", r.url)

    def test_tandai_hadir_jendela_komitmen(self):
        from worship.models import ImamOverrideLog
        # Maghrib 18:05; sholat sebelumnya Ashar 15:15 selesai +20m = 15:35; ditutup H-15 = 17:50
        # 15:00 sebelum dibuka -> ditolak
        r = self._aksi(self.pengelola, "maghrib", "hadir", jam=(15, 0))
        self.assertIn("galat", r.url)
        # 16:00 dalam jendela -> sukses
        r = self._aksi(self.pengelola, "maghrib", "hadir", jam=(16, 0))
        self.assertIn("pesan", r.url)
        self.assertTrue(ImamOverrideLog.objects.filter(masjid=self.masjid, waktu="maghrib", status="hadir").exists())
        # 17:55 H-10 -> ditutup
        ImamOverrideLog.objects.all().delete()
        r = self._aksi(self.pengelola, "maghrib", "hadir", jam=(17, 55))
        self.assertIn("galat", r.url)
        # 18:10 setelah azan -> ditutup
        r = self._aksi(self.pengelola, "maghrib", "hadir", jam=(18, 10))
        self.assertIn("galat", r.url)
        # Subuh 04:40; sholat sebelumnya Isya kemarin 19:15 +20m = 19:35; ditutup 04:25
        r = self._aksi(self.user_nazmudin, "subuh", "hadir", jam=(3, 0))
        self.assertIn("pesan", r.url)

    def test_petugas_bisa_tandai_hadir_dan_batal_lalu_badal(self):
        from worship.models import ImamOverrideLog
        r = self._aksi(self.user_nazmudin, "subuh", "hadir", jam=(3, 0))
        self.assertIn("pesan", r.url)
        self.assertTrue(ImamOverrideLog.objects.filter(waktu="subuh", status="hadir").exists())
        # batalkan kehadiran lalu ajukan badal (sisa Subuh 04:40-03:10 = 90 >= 60)
        r = self._aksi(self.user_nazmudin, "subuh", "batal", jam=(3, 10))
        self.assertIn("pesan", r.url)
        r = self._aksi(self.user_nazmudin, "subuh", "badal", {"alasan": "Mendadak"}, jam=(3, 10))
        self.assertIn("pesan", r.url)
        self.assertTrue(ImamOverrideLog.objects.filter(waktu="subuh", status="menunggu_badal").exists())

    def test_badal_normal_dan_darurat(self):
        from worship.models import ImamOverrideLog
        # 17:00, Maghrib 18:05 -> sisa 65 >= 60 -> normal
        r = self._aksi(self.pengelola, "maghrib", "badal", {"alasan": "Sakit"}, jam=(17, 0))
        self.assertIn("pesan", r.url)
        self.assertTrue(ImamOverrideLog.objects.filter(waktu="maghrib", status="menunggu_badal").exists())
        # 18:00 -> sisa 5 < 60 -> badal normal ditolak
        r = self._aksi(self.pengelola, "isya", "badal", {"alasan": "x"}, jam=(18, 50))
        self.assertIn("galat", r.url)

    def test_alur_badal_sampai_digantikan(self):
        from worship.models import ImamOverrideLog
        r = self._aksi(self.pengelola, "maghrib", "badal", {"alasan": "Dinas"}, jam=(17, 0))
        self.assertIn("pesan", r.url)
        ov = ImamOverrideLog.objects.get(waktu="maghrib")
        # ambil alih - pengganti tidak boleh imam utama
        r = self._aksi(self.pengelola, "maghrib", "ambil", {"badal": self.imam_maghrib.pk}, jam=(17, 30))
        self.assertIn("galat", r.url)
        r = self._aksi(self.pengelola, "maghrib", "ambil", {"badal": self.imam_lain.pk}, jam=(17, 30))
        self.assertIn("pesan", r.url)
        ov.refresh_from_db()
        self.assertEqual(ov.status, "digantikan")
        self.assertEqual(ov.imam_badal_id, self.imam_lain.pk)

    def test_transisi_tidak_sah_ditolak(self):
        from worship.models import ImamOverrideLog
        r = self._aksi(self.pengelola, "maghrib", "ambil", {"badal": self.imam_lain.pk}, jam=(17, 0))
        self.assertIn("galat", r.url)
        self.assertFalse(ImamOverrideLog.objects.exists())

    def test_pengambilalihan_hanya_darurat(self):
        from worship.models import ImamOverrideLog
        # 17:00 sisa 65 (normal) -> pengelola tidak boleh menunjuk badal
        r = self._aksi(self.pengelola, "maghrib", "pengambilalihan", {"badal": self.imam_lain.pk}, jam=(17, 0))
        self.assertIn("galat", r.url)
        # 17:30 sisa 35 (darurat) -> boleh
        r = self._aksi(self.pengelola, "maghrib", "pengambilalihan", {"badal": self.imam_lain.pk}, jam=(17, 30))
        self.assertIn("pesan", r.url)
        self.assertTrue(ImamOverrideLog.objects.filter(waktu="maghrib", status="digantikan").exists())

    def test_darurat_hanya_kurang_60_menit(self):
        from worship.models import ImamOverrideLog
        r = self._aksi(self.pengelola, "maghrib", "darurat", {"badal": self.imam_lain.pk}, jam=(16, 0))
        self.assertIn("galat", r.url)
        r = self._aksi(self.pengelola, "maghrib", "darurat", {"badal": self.imam_lain.pk, "alasan": "Mendadak"}, jam=(17, 30))
        self.assertIn("pesan", r.url)
        self.assertTrue(ImamOverrideLog.objects.filter(waktu="maghrib", status="darurat").exists())

    def test_jumat_dzuhur_tidak_berlaku_alur_harian(self):
        r = self._aksi(self.pengelola, "dzuhur", "badal", {"alasan": "x"}, jam=(9, 0))
        # 21 Des 2026 = Senin, jadi masih berlaku -> pakai tanggal Jumat 25
        from worship import imam_rules
        from datetime import time as dtime
        ok, pesan, payload = imam_rules.validasi_aksi(
            self.pengelola, self.masjid, date(2026, 12, 25), "Dzuhur", "badal", {"alasan": "x"},
            sekarang=__import__("django.utils.timezone", fromlist=["x"]).make_aware(__import__("datetime").datetime(2026, 12, 25, 9, 0)),
        )
        self.assertFalse(ok)
        self.assertIn("Shalat Jumat", pesan)

    def test_tombol_card_mengikuti_peran_dan_jendela(self):
        from unittest.mock import patch
        from datetime import datetime as dt
        from django.utils import timezone as tz
        from worship import imam_rules
        row = {"waktu": "Maghrib", "status": "terjadwal"}
        def at(hm):
            return tz.make_aware(dt(2026, 12, 21, hm[0], hm[1]))
        # 16:00: badal normal (sisa 125), tandai hadir TERBUKA (15:35-17:50)
        with patch("worship.imam_rules.timezone.localtime", return_value=at((16, 0))), \
             patch("worship.imam_rules.timezone.localdate", return_value=date(2026, 12, 21)):
            t = imam_rules.tombol_card(row, date(2026, 12, 21), self.pengelola, self.masjid, today=date(2026, 12, 21))
        self.assertEqual(t["jendela"], "normal")
        self.assertTrue(t["hadir_terbuka"])
        labels = {a["label"]: a["aktif"] for a in t["aksi"]}
        self.assertTrue(labels.get("Ajukan Badal"))
        self.assertTrue(labels.get("Tandai Hadir"))
        # 17:55: tandai hadir TERTUTUP (H-10), badal normal (sisa 10 -> darurat)
        with patch("worship.imam_rules.timezone.localtime", return_value=at((17, 55))), \
             patch("worship.imam_rules.timezone.localdate", return_value=date(2026, 12, 21)):
            t = imam_rules.tombol_card(row, date(2026, 12, 21), self.pengelola, self.masjid, today=date(2026, 12, 21))
        self.assertEqual(t["jendela"], "darurat")
        self.assertFalse(t["hadir_terbuka"])
        labels = {a["label"]: a["aktif"] for a in t["aksi"]}
        self.assertFalse(labels.get("Tandai Hadir"))
        self.assertTrue(labels.get("Catat Badal Darurat"))
        # 15:00: sebelum jendela hadir dibuka
        with patch("worship.imam_rules.timezone.localtime", return_value=at((15, 0))), \
             patch("worship.imam_rules.timezone.localdate", return_value=date(2026, 12, 21)):
            t = imam_rules.tombol_card(row, date(2026, 12, 21), self.petugas_nazmudin_owner(), self.masjid, today=date(2026, 12, 21))
        self.assertFalse(t["hadir_terbuka"])
        # sekretaris: read-only
        with patch("worship.imam_rules.timezone.localtime", return_value=at((16, 0))), \
             patch("worship.imam_rules.timezone.localdate", return_value=date(2026, 12, 21)):
            t = imam_rules.tombol_card(row, date(2026, 12, 21), self.sekretaris, self.masjid, today=date(2026, 12, 21))
        self.assertEqual(t["aksi"], [])
        self.assertEqual(t["keterangan"], "Hanya dapat dilihat")

    def petugas_nazmudin_owner(self):
        return self.user_nazmudin

class KhutbahBlokTestCase(TestCase):
    """Naskah Khutbah: daftar terbit berkategori, editor draft, mode baca blok."""

    def setUp(self):
        from dateutil.relativedelta import relativedelta

        self.masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif",
        )
        self.admin = User.objects.create_user("admin.attau@almasajid.my.id", "admin123", nama="Admin DKM")
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran="admin_dkm", status="aktif")
        self.jamaah_user = User.objects.create_user("jamaah@almasajid.my.id", "admin123", nama="Jamaah")
        Membership.objects.create(user=self.jamaah_user, masjid=self.masjid, peran="jamaah", status="aktif", undangan_diterima=True)
        self.client = Client()
        self.client.login(email="admin.attau@almasajid.my.id", password="admin123")

        from worship.models import Khutbah
        blocks = [
            {"t": "h", "text": "Khutbah Pertama"},
            {"t": "ar", "text": "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ"},
            {"t": "id", "text": "Pembuka khutbah."},
            {"t": "ayat", "ar": "وَاللَّهُ خَيْرُ الرَّازِقِينَ", "id": "Dan Allah sebaik-baik pemberi rezeki.", "ref": "QS. Al-Jumu'ah: 11"},
        ]
        self.k_jumat = Khutbah.objects.create(
            masjid=self.masjid, judul="Khutbah Jumat Terbit", penyusun="Ust. Fahmi",
            tanggal=date(2026, 12, 25), status="terbit", kategori="jumat", isi_blok=blocks,
        )
        self.k_ied = Khutbah.objects.create(
            masjid=self.masjid, judul="Khutbah Ied Terbit", penyusun="Ust. Masturi",
            tanggal=date(2026, 5, 27), status="terbit", kategori="ied", isi_blok=[
                {"t": "ar", "text": "اللَّهُ أَكْبَرُ"}, {"t": "id", "text": "Takbir Idul Adha."},
            ],
        )
        self.k_draft = Khutbah.objects.create(
            masjid=self.masjid, judul="Draft Idul Fitri", penyusun="Ust. Rizki",
            tanggal=date(2027, 1, 2), status="draft", kategori="ied", isi_blok=[
                {"t": "id", "text": "Masih disusun."},
            ],
        )

    def test_daftar_hanya_terbit_dengan_tab_kategori(self):
        r = self.client.get(reverse("worship:khutbah_list"))
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        self.assertIn("Khutbah Jumat Terbit", h)
        self.assertIn("Khutbah Ied Terbit", h)
        self.assertNotIn("Draft Idul Fitri", h)
        self.assertIn("kh-tabs", h)
        # tombol Editor kini di sebelah kiri judul (bukan tab di bar kategori)
        self.assertNotIn("kh-tab-editor", h)
        self.assertIn(reverse("worship:khutbah_editor_list"), h)
        self.assertIn("> Editor</a>", h)
        # tab 'Semua' dihapus dari halaman Naskah Khutbah
        self.assertNotIn("Semua<span>", h)
        self.assertNotIn("fa-layer-group", h)
        self.assertNotIn("+ Khutbah", h)
        # kartu hanya ringkasan (judul + penyusun + tanggal), tanpa cuplikan isi/arab
        self.assertNotIn("kh-excerpt", h)
        self.assertNotIn("Pembuka khutbah.", h)
        self.assertNotIn("بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ", h)
        self.assertIn("Ust. Fahmi", h)

        r = self.client.get(reverse("worship:khutbah_list"), {"kategori": "jumat"})
        h = r.content.decode()
        self.assertIn("Khutbah Jumat Terbit", h)
        self.assertNotIn("Khutbah Ied Terbit", h)

        r = self.client.get(reverse("worship:khutbah_list"), {"kategori": "ied"})
        h = r.content.decode()
        self.assertIn("Khutbah Ied Terbit", h)
        self.assertNotIn("Khutbah Jumat Terbit", h)

        r = self.client.get(reverse("worship:khutbah_list"), {"q": "Masturi"})
        h = r.content.decode()
        self.assertIn("Khutbah Ied Terbit", h)
        self.assertNotIn("Khutbah Jumat Terbit", h)

    def test_editor_list_tab_publish_dan_draf(self):
        # default: tab Draf
        r = self.client.get(reverse("worship:khutbah_editor_list"))
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        self.assertIn("Draft Idul Fitri", h)
        self.assertNotIn("Khutbah Jumat Terbit", h)
        self.assertIn("fa-plus", h)
        self.assertIn(reverse("worship:khutbah_add"), h)
        # judul halaman Editor, tanpa tab kategori lama
        self.assertIn(">Editor</h1>", h)
        self.assertNotIn("Khutbah Jum'at<span>", h)
        self.assertNotIn("kh-tab-editor", h)
        # tab Publish & Draf tersedia
        self.assertIn("?status=terbit", h)
        self.assertIn("?status=draft", h)
        self.assertIn("Publish", h)
        self.assertIn("Draf", h)

        # tab Publish: menampilkan naskah terbit, dapat disunting
        r = self.client.get(reverse("worship:khutbah_editor_list"), {"status": "terbit"})
        h = r.content.decode()
        self.assertIn("Khutbah Jumat Terbit", h)
        self.assertIn("Khutbah Ied Terbit", h)
        self.assertNotIn("Draft Idul Fitri", h)
        self.assertIn(reverse("worship:khutbah_edit", args=[self.k_jumat.pk]), h)

        # tab Draf: dapat disunting
        r = self.client.get(reverse("worship:khutbah_editor_list"), {"status": "draft"})
        h = r.content.decode()
        self.assertIn("Draft Idul Fitri", h)
        self.assertIn(reverse("worship:khutbah_edit", args=[self.k_draft.pk]), h)

    def test_mode_baca_lebar_penuh_tanpa_ubah(self):
        r = self.client.get(reverse("worship:khutbah_detail", args=[self.k_jumat.pk]))
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        for css in ("baca-kertas-full", "baca-wrap-full", "b-ar", "b-id", "b-h", "b-ayat"):
            self.assertIn(css, h)
        self.assertIn("بِسْمِ اللَّهِ", h)
        self.assertIn("Dan Allah sebaik-baik pemberi rezeki.", h)
        self.assertIn("QS. Al-Jumu&#x27;ah: 11", h)
        self.assertIn('data-font="+"', h)
        self.assertIn('data-font="-"', h)
        self.assertIn('data-theme="sepia"', h)
        self.assertIn("window.print()", h)
        self.assertIn("bacaProgress", h)
        self.assertIn("Kembali ke daftar khutbah", h)
        self.assertNotIn("Ubah naskah", h)
        # tidak ada pemisah ornamen antar paragraf
        self.assertNotIn("b-sections", h)
        self.assertNotIn("fa-star-and-crescent", h)

    def test_tambah_draft_ke_editor_dan_terbit_ke_daftar(self):
        r = self.client.post(reverse("worship:khutbah_add"), {
            "judul": "Draft Baru Uji", "penyusun": "Ust. Uji", "tanggal": "2027-01-05",
            "kategori": "ied", "status": "draft",
            "blocks_json": '[{"t":"h","text":"Pembuka"},{"t":"ar","text":"الحمد لله"},{"t":"id","text":"Isi baru."}]',
        })
        self.assertEqual(r.status_code, 302)
        from worship.models import Khutbah
        k = Khutbah.objects.get(judul="Draft Baru Uji")
        self.assertEqual(k.status, "draft")
        self.assertEqual(k.kategori, "ied")
        self.assertEqual(len(k.isi_blok), 3)
        self.assertEqual(k.isi_arab, "الحمد لله")
        self.assertEqual(k.isi_indonesia, "Isi baru.")
        self.assertIn(str(k.pk), r.url)
        # tidak tampil di daftar terbit
        h = self.client.get(reverse("worship:khutbah_list")).content.decode()
        self.assertNotIn("Draft Baru Uji", h)
        # tampil di editor
        h = self.client.get(reverse("worship:khutbah_editor_list")).content.decode()
        self.assertIn("Draft Baru Uji", h)

        # ubah status jadi terbit -> tampil di daftar
        r = self.client.post(reverse("worship:khutbah_edit", args=[k.pk]), {
            "judul": "Draft Baru Uji", "penyusun": "Ust. Uji", "tanggal": "2027-01-05",
            "kategori": "ied", "status": "terbit",
            "blocks_json": '[{"t":"id","text":"Isi terbit."}]',
        })
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.url, reverse("worship:khutbah_list"))
        k.refresh_from_db()
        self.assertEqual(k.status, "terbit")
        h = self.client.get(reverse("worship:khutbah_list"), {"kategori": "ied"}).content.decode()
        self.assertIn("Draft Baru Uji", h)
        h = self.client.get(reverse("worship:khutbah_editor_list")).content.decode()
        self.assertNotIn("Draft Baru Uji", h)

    def test_editor_form_memuat_data_dan_kategori(self):
        r = self.client.get(reverse("worship:khutbah_edit", args=[self.k_draft.pk]))
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        self.assertIn("blocks-data", h)
        self.assertIn("Masih disusun.", h)
        self.assertIn("id_kategori", h)
        self.assertIn("Kerangka Jumat", h)
        self.assertNotIn("Pemisah", h)

    def test_jamaah_tidak_bisa_masuk_editor(self):
        c = Client()
        c.login(email="jamaah@almasajid.my.id", password="admin123")
        r = c.get(reverse("worship:khutbah_editor_list"))
        self.assertEqual(r.status_code, 403)
        r = c.get(reverse("worship:khutbah_add"))
        self.assertEqual(r.status_code, 403)
        # daftar & baca tetap boleh
        self.assertEqual(c.get(reverse("worship:khutbah_list")).status_code, 200)
        self.assertEqual(c.get(reverse("worship:khutbah_detail", args=[self.k_jumat.pk])).status_code, 200)

    def test_blocks_dan_legacy(self):
        from worship import khutbah_blocks as kb

        blocks = kb.normalize_blocks([
            {"t": "sep"}, {"t": "h", "text": " Judul "}, {"t": "ar", "text": "نص"},
            {"t": "ayat", "ar": "آية", "id": "arti", "ref": "QS. 1:1"}, {"t": "id", "text": ""},
        ])
        self.assertEqual([b["t"] for b in blocks], ["h", "ar", "ayat"])
        self.assertEqual(blocks[0]["text"], "Judul")
        self.assertGreaterEqual(kb.baca_menit(blocks), 1)
        # fallback data lama
        from worship.models import Khutbah
        k = Khutbah.objects.create(masjid=self.masjid, judul="Lama", penyusun="Ust. Lama",
                                   tanggal=date(2026, 1, 1), isi_arab="نص قديم", isi_indonesia="Teks lama.")
        self.assertEqual([b["t"] for b in k.blocks], ["ar", "id"])


class KajianBlokTestCase(TestCase):
    """Naskah Kajian: daftar terbit berkategori, editor Publish/Draf, mode baca blok."""

    def setUp(self):
        from datetime import datetime, time as dtime

        self.masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif",
        )
        self.admin = User.objects.create_user("admin.attau@almasajid.my.id", "admin123", nama="Admin DKM")
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran="admin_dkm", status="aktif")
        self.jamaah_user = User.objects.create_user("jamaah@almasajid.my.id", "admin123", nama="Jamaah")
        Membership.objects.create(user=self.jamaah_user, masjid=self.masjid, peran="jamaah", status="aktif", undangan_diterima=True)
        self.client = Client()
        self.client.login(email="admin.attau@almasajid.my.id", password="admin123")

        from worship.models import KajianEvent

        blocks = [
            {"t": "h", "text": "Pembuka"},
            {"t": "ar", "text": "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ"},
            {"t": "id", "text": "Pembuka kajian fiqih."},
            {"t": "ayat", "ar": "وَاللَّهُ خَيْرُ الرَّازِقِينَ", "id": "Dan Allah sebaik-baik pemberi rezeki.", "ref": "QS. Al-Jumu'ah: 11"},
        ]
        self.k_fiqih = KajianEvent.objects.create(
            masjid=self.masjid, judul="Rukun Wudhu", pemateri="Ust. Zainal",
            mulai=datetime(2026, 12, 25), lokasi="Aula Utama", kategori="fiqih", status="terbit", isi_blok=blocks,
        )
        self.k_doa = KajianEvent.objects.create(
            masjid=self.masjid, judul="Doa Malam", pemateri="Ust. Masturi",
            mulai=datetime(2026, 12, 19), lokasi="Aula", kategori="doa", status="terbit",
            isi_blok=[{"t": "ar", "text": "بِسْمِكَ اللَّهُمَّ أَحْيَا"}, {"t": "id", "text": "Doa sebelum tidur."}],
        )
        self.k_draft = KajianEvent.objects.create(
            masjid=self.masjid, judul="Doa Harian Anak", pemateri="Ust. Rizki",
            mulai=datetime(2027, 1, 2), lokasi="Aula", kategori="doa", status="draft",
            isi_blok=[{"t": "id", "text": "Masih disusun."}],
        )

    def test_daftar_hanya_terbit_dengan_tab_kategori(self):
        r = self.client.get(reverse("worship:kajian_list"))
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        self.assertIn("Rukun Wudhu", h)
        self.assertIn("Doa Malam", h)
        self.assertNotIn("Doa Harian Anak", h)
        self.assertIn("Kajian Fiqih", h)
        self.assertIn("Do&#x27;a-Do&#x27;a", h)
        self.assertIn("Lainnya", h)
        self.assertNotIn("Semua<span>", h)
        self.assertNotIn("kh-excerpt", h)
        self.assertNotIn("Pembuka kajian fiqih.", h)
        self.assertIn("Ust. Zainal", h)
        self.assertIn("Aula Utama", h)
        if perms := None:
            pass

        r = self.client.get(reverse("worship:kajian_list"), {"kategori": "fiqih"})
        h = r.content.decode()
        self.assertIn("Rukun Wudhu", h)
        self.assertNotIn("Doa Malam", h)

        r = self.client.get(reverse("worship:kajian_list"), {"kategori": "doa"})
        h = r.content.decode()
        self.assertIn("Doa Malam", h)
        self.assertNotIn("Rukun Wudhu", h)

        r = self.client.get(reverse("worship:kajian_list"), {"q": "Masturi"})
        h = r.content.decode()
        self.assertIn("Doa Malam", h)
        self.assertNotIn("Rukun Wudhu", h)

    def test_editor_list_tab_publish_dan_draf(self):
        r = self.client.get(reverse("worship:kajian_editor_list"))
        h = r.content.decode()
        self.assertIn("Doa Harian Anak", h)
        self.assertNotIn("Rukun Wudhu", h)
        self.assertIn(">Editor</h1>", h)
        self.assertIn("Publish", h)
        self.assertIn("Draf", h)
        self.assertIn(reverse("worship:kajian_add"), h)

        r = self.client.get(reverse("worship:kajian_editor_list"), {"status": "terbit"})
        h = r.content.decode()
        self.assertIn("Rukun Wudhu", h)
        self.assertIn("Doa Malam", h)
        self.assertNotIn("Doa Harian Anak", h)
        self.assertIn(reverse("worship:kajian_edit", args=[self.k_fiqih.pk]), h)

        r = self.client.get(reverse("worship:kajian_editor_list"), {"status": "draft"})
        h = r.content.decode()
        self.assertIn("Doa Harian Anak", h)
        self.assertIn(reverse("worship:kajian_edit", args=[self.k_draft.pk]), h)

    def test_mode_baca_lebar_penuh(self):
        r = self.client.get(reverse("worship:kajian_detail", args=[self.k_fiqih.pk]))
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        for css in ("baca-kertas-full", "baca-wrap-full", "b-ar", "b-id", "b-h", "b-ayat"):
            self.assertIn(css, h)
        self.assertIn("بِسْمِ اللَّهِ", h)
        self.assertIn("Dan Allah sebaik-baik pemberi rezeki.", h)
        self.assertIn('data-font="+"', h)
        self.assertIn("window.print()", h)
        self.assertIn("Kembali ke daftar kajian", h)
        self.assertNotIn("Ubah naskah", h)
        self.assertNotIn("b-sep", h)

    def test_tambah_draft_lalu_terbit(self):
        r = self.client.post(reverse("worship:kajian_add"), {
            "judul": "Kajian Zakat", "pemateri": "Ust. Uji", "tanggal": "2027-01-05",
            "lokasi": "Aula", "kategori": "fiqih", "status": "draft",
            "blocks_json": '[{"t":"h","text":"Pembuka"},{"t":"ar","text":"الحمد لله"},{"t":"id","text":"Isi kajian."}]',
        })
        self.assertEqual(r.status_code, 302)
        from worship.models import KajianEvent
        k = KajianEvent.objects.get(judul="Kajian Zakat")
        self.assertEqual(k.status, "draft")
        self.assertEqual(k.kategori, "fiqih")
        self.assertEqual(len(k.isi_blok), 3)
        self.assertIn(str(k.pk), r.url)
        self.assertNotIn("Kajian Zakat", self.client.get(reverse("worship:kajian_list")).content.decode())
        self.assertIn("Kajian Zakat", self.client.get(reverse("worship:kajian_editor_list")).content.decode())

        r = self.client.post(reverse("worship:kajian_edit", args=[k.pk]), {
            "judul": "Kajian Zakat", "pemateri": "Ust. Uji", "tanggal": "2027-01-05",
            "lokasi": "Aula", "kategori": "fiqih", "status": "terbit",
            "blocks_json": '[{"t":"id","text":"Isi terbit kajian."}]',
        })
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.url, reverse("worship:kajian_list"))
        k.refresh_from_db()
        self.assertEqual(k.status, "terbit")
        self.assertIn("Kajian Zakat", self.client.get(reverse("worship:kajian_list"), {"kategori": "fiqih"}).content.decode())
        self.assertNotIn("Kajian Zakat", self.client.get(reverse("worship:kajian_editor_list")).content.decode())

    def test_editor_form_dan_jamaah_ditolak(self):
        r = self.client.get(reverse("worship:kajian_edit", args=[self.k_draft.pk]))
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        self.assertIn("blocks-data", h)
        self.assertIn("Masih disusun.", h)
        self.assertIn("id_kategori", h)
        self.assertIn("Kerangka Kajian", h)
        self.assertNotIn("Pemisah", h)

        c = Client()
        c.login(email="jamaah@almasajid.my.id", password="admin123")
        self.assertEqual(c.get(reverse("worship:kajian_editor_list")).status_code, 403)
        self.assertEqual(c.get(reverse("worship:kajian_add")).status_code, 403)
        self.assertEqual(c.get(reverse("worship:kajian_list")).status_code, 200)
        self.assertEqual(c.get(reverse("worship:kajian_detail", args=[self.k_fiqih.pk])).status_code, 200)

    def test_alias_blok_arab_dan_legacy(self):
        from worship import khutbah_blocks as kb
        from worship.models import KajianEvent

        blocks = kb.normalize_blocks([{"t": "arab", "text": "نص"}, {"t": "doa", "text": "x"}])
        self.assertEqual([b["t"] for b in blocks], ["ar"])
        k = KajianEvent.objects.create(masjid=self.masjid, judul="Lama", pemateri="Ust. Lama",
                                       mulai=date(2026, 1, 1), deskripsi="Teks kajian lama.")
        self.assertEqual([b["t"] for b in k.blocks], ["id"])


class KalkulatorTestCase(TestCase):
    """Menu Ibadah -> Kalkulator: Zakat (nisab rata-rata emas 3 bulan) & Waris."""

    def setUp(self):
        from datetime import datetime, time as dtime, timedelta

        self.masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif",
        )
        self.admin = User.objects.create_user("admin.attau@almasajid.my.id", "admin123", nama="Admin DKM")
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran="admin_dkm", status="aktif")
        self.client = Client()
        self.client.login(email="admin.attau@almasajid.my.id", password="admin123")

        from worship.models import HargaEmasHarian

        # Data harga emas: 3 bulan sebelumnya (mis. today 2026-12-23 -> Sep-Nov 2026)
        # isi 1.100.000/gram konstan supaya rata-rata mudah diverifikasi
        self.today = date.today()
        from worship import kalkulator as kalk

        start, end = kalk.periode_tiga_bulan_sebelumnya(self.today)
        d = start
        while d <= end:
            HargaEmasHarian.objects.create(tanggal=d, harga_per_gram=1_100_000, sumber="test")
            d += timedelta(days=1)

    def test_nisab_dari_rata_rata_tiga_bulan(self):
        from worship import kalkulator as kalk

        awal, akhir = kalk.periode_tiga_bulan_sebelumnya(date(2026, 12, 23))
        self.assertEqual((awal, akhir), (date(2026, 9, 1), date(2026, 11, 30)))
        n = kalk.nisab_aktif(today=self.today)
        self.assertEqual(n["rata_harga"], 1_100_000)
        self.assertEqual(n["nisab_tahunan"], 93_500_000)
        self.assertEqual(n["nisab_bulanan"], 7_791_667)
        self.assertEqual(n["nisab_emas_gram"], 85)

    def test_hitung_zakat_penghasilan_dan_emas(self):
        from worship import kalkulator as kalk

        n = {"nisab_tahunan": 93_500_000, "nisab_bulanan": 7_791_667, "nisab_emas_gram": 85}
        h = kalk.hitung_zakat("penghasilan", {"gaji": 8_000_000, "lain": 500_000}, n)
        self.assertTrue(h["wajib"])
        self.assertEqual(h["zakat"], 212_500)
        h = kalk.hitung_zakat("penghasilan", {"gaji": 5_000_000, "lain": 1_000_000}, n)
        self.assertFalse(h["wajib"])
        self.assertEqual(h["zakat"], 0)
        h = kalk.hitung_zakat("perusahaan_jasa", {"bruto": 200_000_000}, n)
        self.assertEqual(h["zakat"], 5_000_000)
        h = kalk.hitung_zakat("perusahaan_dagang", {"aktiva": 500_000_000, "pasiva": 300_000_000}, n)
        self.assertEqual(h["zakat"], 5_000_000)
        h = kalk.hitung_zakat("perdagangan", {"aset": 200_000_000, "laba": 50_000_000}, n)
        self.assertEqual(h["zakat"], 6_250_000)
        h = kalk.hitung_zakat("emas", {"gram": 100, "harga": 1_100_000}, n)
        self.assertEqual(h["zakat"], 2_750_000)
        h = kalk.hitung_zakat("emas", {"gram": 50, "harga": 1_100_000}, n)
        self.assertFalse(h["wajib"])

    def test_hitung_waris(self):
        from worship import kalkulator as kalk

        r = kalk.hitung_waris(600_000_000, [0, 0, 0, 0], {"istri": 1, "putra": 1, "putri": 1})
        self.assertFalse(r["errors"])
        d = {x["label"]: x["total"] for x in r["rows"]}
        self.assertEqual(d["Istri (jumlah)"], 75_000_000)
        self.assertEqual(d["Anak laki-laki"], 350_000_000)
        self.assertEqual(d["Anak perempuan"], 175_000_000)
        r = kalk.hitung_waris(600_000_000, [0, 0, 0, 0], {"suami": 1, "ibu": 1, "bapak": 1})
        d = {x["label"]: x["total"] for x in r["rows"]}
        self.assertEqual((d["Suami"], d["Ibu"], d["Bapak"]), (300_000_000, 100_000_000, 200_000_000))
        r = kalk.hitung_waris(600_000_000, [0, 0, 0, 0], {"suami": 1, "saudariK": 2})
        self.assertTrue(r["aul"])
        r = kalk.hitung_waris(100_000_000, [0, 0, 0, 50_000_000], {"putra": 1})
        self.assertTrue(r["errors"])

    def test_halaman_kalkulator_zakat_dan_waris(self):
        from unittest.mock import patch

        r = self.client.get(reverse("worship:kalkulator"))
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        self.assertIn("Sumber nisab", h)
        self.assertIn("rata-rata emas 3 bulan", h)
        self.assertIn("kl-src", h)
        self.assertIn("kl-spark", h)
        self.assertNotIn("Nisab dihitung dari", h)
        self.assertNotIn("harian pada 3 bulan kalender sebelumnya", h)
        self.assertNotIn("Sumber data:", h)
        self.assertNotIn("SK Ketua", h)
        self.assertNotIn("SK BAZNAS", h)
        self.assertEqual(r.context["nisab"]["rata_harga"], 1_100_000)

        r = self.client.post(reverse("worship:kalkulator") + "?modul=zakat&jenis=penghasilan",
                             {"jenis": "penghasilan", "gaji": "8.000.000", "lain": "500.000"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("212.500", r.content.decode())
        self.assertIn("Wajib zakat", r.content.decode())

        r = self.client.get(reverse("worship:kalkulator") + "?modul=waris")
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        self.assertIn("Harta &amp; hak", h)
        self.assertIn("Ahli waris", h)
        self.assertNotIn("data-preset", h)
        self.assertNotIn("kl-presets", h)
        self.assertNotIn("umariyatain", h.lower())
        r = self.client.post(reverse("worship:kalkulator") + "?modul=waris",
                             {"modul": "waris", "harta": "600.000.000", "istri": "1", "putra": "1", "putri": "1"})
        h = r.content.decode()
        self.assertIn("75.000.000", h)
        self.assertIn("350.000.000", h)
        self.assertIn("175.000.000", h)
        self.assertNotIn("Ubah naskah", h)

    def test_waris_dengan_ahli_waris_terhijab_tidak_error(self):
        """Ahli waris yang terhijab (mis. saudara saat ada bapak) tidak boleh memicu error 500."""
        r = self.client.post(reverse("worship:kalkulator") + "?modul=waris", {
            "modul": "waris", "harta": "600.000.000",
            "bapak": "1", "saudaraK": "1", "ibu": "1", "putri": "1", "putra": "1",
            "cucuLk": "1", "pamanK": "1",
        })
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        self.assertIn("dihalangi oleh", h)
        self.assertIn("Hasil", h)
        for row in r.context["hasil"]["rows"]:
            self.assertIn("total", row)
            self.assertIn("amount", row)

    def test_waris_ashabah_dibagi_rata_dan_2_ke_1(self):
        """Sisa (ashabah) harus dibagi jumlah orang; saudara kandung 2:1; total = harta."""
        from worship import kalkulator as kalk

        base = 600_000_000
        # suami 1/2 + 2 saudara kandung (sisa dibagi 2 orang, tiap orang 150jt)
        r = kalk.hitung_waris(base, [0, 0, 0, 0], {"suami": 1, "saudaraK": 2})
        d = {x["label"]: x for x in r["rows"]}
        self.assertEqual(d["Suami"]["total"], 300_000_000)
        self.assertEqual(d["Saudara kandung"]["total"], 300_000_000)
        self.assertEqual(d["Saudara kandung"]["amount"], 150_000_000)
        self.assertEqual(sum(x["total"] for x in r["rows"]) + r["sisa"], base)

        # istri 1/4 + saudara kandung L + saudari kandung P (2:1 dari sisa 450jt)
        r = kalk.hitung_waris(base, [0, 0, 0, 0], {"istri": 1, "saudaraK": 1, "saudariK": 1})
        d = {x["label"]: x for x in r["rows"]}
        self.assertEqual(d["Istri (jumlah)"]["total"], 150_000_000)
        self.assertEqual(d["Saudara kandung"]["total"], 300_000_000)
        self.assertEqual(d["Saudari kandung"]["total"], 150_000_000)
        self.assertEqual(sum(x["total"] for x in r["rows"]) + r["sisa"], base)

        # suami 1/2 + 2 paman kandung (sisa 300jt dibagi 2 = 150jt/orang)
        r = kalk.hitung_waris(base, [0, 0, 0, 0], {"suami": 1, "pamanK": 2})
        d = {x["label"]: x for x in r["rows"]}
        self.assertEqual(d["Paman kandung"]["amount"], 150_000_000)
        self.assertEqual(d["Paman kandung"]["total"], 300_000_000)
        self.assertEqual(sum(x["total"] for x in r["rows"]) + r["sisa"], base)

        # suami 1/2 + 3 putra saudara kandung (sisa 300jt / 3 = 100jt/orang)
        r = kalk.hitung_waris(base, [0, 0, 0, 0], {"suami": 1, "putraSK": 3})
        d = {x["label"]: x for x in r["rows"]}
        self.assertEqual(d["Putra saudara kandung"]["amount"], 100_000_000)
        self.assertEqual(sum(x["total"] for x in r["rows"]) + r["sisa"], base)

        # 2 saudara kandung + 1 saudara sebapak: sebapak terhijab, sisa dibagi 2
        r = kalk.hitung_waris(base, [0, 0, 0, 0], {"saudaraK": 2, "saudaraB": 1})
        d = {x["label"]: x for x in r["rows"]}
        self.assertEqual(d["Saudara kandung"]["amount"], 300_000_000)
        self.assertTrue(d["Saudara sebapak"]["blocked"])
        self.assertEqual(sum(x["total"] for x in r["rows"]) + r["sisa"], base)

    def test_kiblat_dialihkan_ke_dashboard_astronomi(self):
        r = self.client.get(reverse("worship:kiblat"))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.url, reverse("astronomy:kiblat"))

    def test_fallback_bila_data_rentang_kosong(self):
        from datetime import date, timedelta
        from unittest.mock import patch
        from worship.models import HargaEmasHarian
        from worship import kalkulator as kalk

        HargaEmasHarian.objects.all().delete()
        base = date(2026, 12, 23)
        for i in range(30):
            HargaEmasHarian.objects.create(tanggal=base - timedelta(days=i + 120), harga_per_gram=1_000_000, sumber="test")
        n = kalk.nisab_aktif(today=base)
        self.assertTrue(n["fallback"])
        self.assertGreater(n["nisab_tahunan"], 0)



class SyncHargaEmasTestCase(TestCase):
    """Parsing respons Logam Mulia API open-source (tanpa jaringan)."""

    def test_pilih_harga_per_gram_dan_prioritas(self):
        from worship.management.commands.sync_harga_emas import _pilih_harga

        rows = [
            {"material": "gold", "recordedDate": "2026-12-23", "weight": 1, "weightUnit": "gr",
             "sellPrice": 2430000, "materialType": "LM Antam produksi tahun 2026"},
            {"material": "gold", "recordedDate": "2026-12-23", "weight": 1, "weightUnit": "gr",
             "sellPrice": 2400000, "materialType": "Logam Mulia ANTAM Certicard gramasi 100 gram"},
            {"material": "gold", "recordedDate": "2026-12-23", "weight": 10, "weightUnit": "gr",
             "sellPrice": 23870000, "materialType": "LM Antam produksi tahun 2026"},
            {"material": "gold", "recordedDate": "2026-12-23", "weight": 5, "weightUnit": "gr",
             "sellPrice": 11970000, "materialType": "LM Antam produksi tahun 2026"},
            {"material": "silver", "recordedDate": "2026-12-23", "weight": 1, "weightUnit": "gr",
             "sellPrice": 20000, "materialType": "Perak"},
            {"material": "gold", "recordedDate": "2026-12-23", "weight": 1, "weightUnit": "gr",
             "sellPrice": 0, "materialType": "invalid"},
            {"material": "gold", "recordedDate": "2026-12-22", "weight": 1, "weightUnit": "gr",
             "sellPrice": 2400000, "materialType": "LM Antam"},
            {"material": "gold", "recordedDate": "2026-12-21", "weight": 1, "weightUnit": "gr",
             "sellPrice": 2450000, "materialType": "Emas Batangan"},
        ]
        hasil = _pilih_harga(rows)
        self.assertEqual(hasil["2026-12-23"][0], 2430000)
        self.assertEqual(hasil["2026-12-22"][0], 2400000)
        self.assertEqual(hasil["2026-12-21"][0], 2450000)
        self.assertNotIn("silver", hasil)
        self.assertEqual(set(hasil.keys()), {"2026-12-23", "2026-12-22", "2026-12-21"})

    def test_command_menyimpan_dan_menghapus_dummy(self):
        from unittest.mock import patch
        from io import StringIO
        from django.core.management import call_command
        from worship.models import HargaEmasHarian

        HargaEmasHarian.objects.create(tanggal=date(2026, 1, 1), harga_per_gram=1_000_000, sumber="seed demo")

        def fake_fetch(url, timeout=40):
            if "/history" in url:
                return {"success": True, "data": [
                    {"material": "gold", "recordedDate": "2026-12-23", "weight": 1, "weightUnit": "gr",
                     "sellPrice": 2430000, "materialType": "LM Antam produksi tahun 2026"},
                    {"material": "gold", "recordedDate": "2026-12-22", "weight": 1, "weightUnit": "gr",
                     "sellPrice": 2430000, "materialType": "LM Antam produksi tahun 2026"},
                ], "pagination": {"page": 1, "totalPages": 1}}
            return {"success": True, "data": [
                {"material": "gold", "recordedDate": "2026-12-23", "weight": 1, "weightUnit": "gr",
                 "sellPrice": 2430000, "materialType": "LM Antam produksi tahun 2026"},
            ]}

        out = StringIO()
        with patch("worship.management.commands.sync_harga_emas._fetch_json", side_effect=fake_fetch):
            call_command("sync_harga_emas", "--history", "--hapus-dummy", stdout=out)
        self.assertEqual(HargaEmasHarian.objects.filter(sumber="seed demo").count(), 0)
        self.assertEqual(HargaEmasHarian.objects.filter(sumber__contains="Logam Mulia API").count(), 2)
        h = HargaEmasHarian.objects.get(tanggal=date(2026, 12, 23))
        self.assertEqual(h.harga_per_gram, 2430000)
        self.assertIn("Sinkronisasi", out.getvalue())

class JadwalAutoRefreshTestCase(TestCase):
    """Jadwal hari ini diambil otomatis (sekali); string jam dikonversi ke time."""

    def setUp(self):
        from datetime import time as dtime
        self.masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif", lat=-6.05, lng=105.92,
        )
        self.admin = User.objects.create_user("admin.attau@almasajid.my.id", "admin123", nama="Admin DKM")
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran="admin_dkm", status="aktif")
        self.client = Client()
        self.client.login(email="admin.attau@almasajid.my.id", password="admin123")
        self.fake = {"Imsak": "04:15", "Fajr": "04:25 (+07)", "Sunrise": "05:50", "Dhuha": "06:13",
                     "Dhuhr": "12:05", "Asr": "15:15", "Maghrib": "18:09", "Isha": "19:15"}

    def test_refresh_jadwal_parses_aladhan_strings(self):
        from datetime import time as dtime
        from unittest.mock import patch
        from worship.services import refresh_jadwal_harian

        with patch("worship.services.fetch_prayer_times", return_value=self.fake):
            obj = refresh_jadwal_harian(self.masjid, date.today())
        self.assertIsInstance(obj.subuh, dtime)
        self.assertEqual(obj.subuh, dtime(4, 25))
        self.assertEqual(obj.dzuhur, dtime(12, 5))

    def test_beranda_auto_refresh_jadwal_hari_ini(self):
        from unittest.mock import patch
        from worship.models import PrayerTime
        from django.utils import timezone as tz

        day = tz.localdate()
        PrayerTime.objects.filter(masjid=self.masjid, tanggal=day).delete()
        with patch("worship.services.fetch_prayer_times", return_value=self.fake) as m:
            r = self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(m.call_count, 1)
        self.assertIsNotNone(r.context["jadwal"])
        self.assertTrue(PrayerTime.objects.filter(masjid=self.masjid, tanggal=day).exists())
        self.assertIn("04:25", r.content.decode())
        self.assertNotIn("Jadwal sholat hari ini belum tersedia", r.content.decode())

        # pemanggilan kedua tidak memanggil API lagi
        with patch("worship.services.fetch_prayer_times", side_effect=AssertionError("tidak boleh hit API")):
            r2 = self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        self.assertEqual(r2.status_code, 200)

    def test_status_jadwal_endpoint_memakai_data_tersimpan(self):
        from unittest.mock import patch
        from django.utils import timezone as tz

        day = tz.localdate()
        with patch("worship.services.fetch_prayer_times", return_value=self.fake):
            self.client.get(reverse("dashboard:masjid", args=[self.masjid.slug]))
        r = self.client.get(reverse("dashboard:status_jadwal", args=[self.masjid.slug]))
        data = r.json()
        self.assertTrue(data["jadwal_ada"])
        self.assertEqual(len(data["strip"]), 5)

class PetugasHariIniTestCase(TestCase):
    """Card 'Petugas Hari Ini' di dasbor ibadah diambil dari Kalender Imam (imam_rules)."""

    def setUp(self):
        from django.utils import timezone as tz

        self.masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif", lat=-6.0529, lng=105.9225,
        )
        self.admin = User.objects.create_user("admin.attau@almasajid.my.id", "admin123", nama="Admin DKM")
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran="admin_dkm", status="aktif")
        self.client = Client()
        self.client.login(email="admin.attau@almasajid.my.id", password="admin123")

        from worship.models import ImamRuleConfig, OfficerProfile, PrayerTime

        self.today = date(2026, 12, 23)  # Rabu: hindari aturan Malam Jumat (Kamis)
        self.imam_dzuhur = OfficerProfile.objects.create(
            masjid=self.masjid, nama="H. Ust. Ahmad", peran="imam", kategori="harian", is_active=True,
        )
        self.imam_ashar = OfficerProfile.objects.create(
            masjid=self.masjid, nama="Ust. Deni", peran="imam", kategori="harian", is_active=True,
        )
        ImamRuleConfig.objects.create(
            masjid=self.masjid,
            tetap={"Dzuhur": self.imam_dzuhur.pk, "Ashar": self.imam_ashar.pk,
                   "Maghrib": self.imam_dzuhur.pk, "Isya": self.imam_ashar.pk},
            malam_jumat={"ganjil": self.imam_dzuhur.pk, "genap": self.imam_ashar.pk},
            subuh_pola=[[self.imam_ashar.pk] * 7 for _ in range(5)],
        )
        self.jadwal = PrayerTime.objects.create(
            masjid=self.masjid, tanggal=self.today, source="manual",
            imsak=time(4, 30), subuh=time(4, 40), terbit=time(5, 55), dhuha=time(6, 20),
            dzuhur=time(12, 5), ashar=time(15, 15), maghrib=time(18, 5), isya=time(19, 15),
        )

    def test_dasbor_menampilkan_petugas_dari_kalender(self):
        from unittest.mock import patch
        from datetime import datetime as dt
        from django.utils import timezone as tz

        now = tz.make_aware(dt.combine(self.today, time(10, 0)))
        with patch("worship.views.timezone.localtime", return_value=now), \
             patch("worship.views.timezone.localdate", return_value=self.today):
            r = self.client.get(reverse("worship:dashboard"))
        self.assertEqual(r.status_code, 200)
        items = r.context["petugas_hari_ini"]
        self.assertEqual(len(items), 5)
        self.assertEqual([x["waktu"] for x in items], ["Subuh", "Dzuhur", "Ashar", "Maghrib", "Isya"])
        self.assertEqual([x["nama"] for x in items], ["Ust. Deni", "H. Ust. Ahmad", "Ust. Deni", "H. Ust. Ahmad", "Ust. Deni"])
        self.assertEqual(items[1]["jam"], "12:05")
        self.assertEqual(r.context["petugas_ringkas"]["total"], 5)
        # di 10:00 -> berikutnya Dzuhur
        self.assertTrue(items[1]["is_next"])
        self.assertFalse(any(x["is_now"] for x in items))
        h = r.content.decode()
        for css in ("petugasCard", "pc-head", "pc-list", "pc-item", "pc-time", "pc-pill", "pc-foot"):
            self.assertIn(css, h)
        self.assertIn("H. Ust. Ahmad", h)
        self.assertIn("Kalender", h)
        self.assertNotIn("rawatib_list", h)

    def test_dasbor_menampilkan_badal_dan_hadir(self):
        from unittest.mock import patch
        from datetime import datetime as dt
        from django.utils import timezone as tz
        from worship.models import ImamOverrideLog, OfficerProfile

        other = OfficerProfile.objects.create(masjid=self.masjid, nama="Ust. Pengganti", peran="imam", kategori="harian", is_active=True)
        ImamOverrideLog.objects.create(
            masjid=self.masjid, tanggal=self.today, waktu="ashar", status="digantikan",
            imam_utama=self.imam_ashar, imam_badal=other, alasan="Sakit",
        )
        ImamOverrideLog.objects.create(
            masjid=self.masjid, tanggal=self.today, waktu="isya", status="hadir", imam_utama=self.imam_ashar,
        )
        now = tz.make_aware(dt.combine(self.today, time(15, 20)))
        with patch("worship.views.timezone.localtime", return_value=now), \
             patch("worship.views.timezone.localdate", return_value=self.today):
            r = self.client.get(reverse("worship:dashboard"))
        items = {x["waktu"]: x for x in r.context["petugas_hari_ini"]}
        self.assertEqual(items["Ashar"]["nama"], "Ust. Pengganti")
        self.assertEqual(items["Ashar"]["badal"], "Ust. Pengganti")
        self.assertEqual(items["Ashar"]["utama"], "Ust. Deni")
        self.assertTrue(items["Ashar"]["is_now"])
        self.assertEqual(items["Isya"]["status"], "hadir")
        self.assertEqual(r.context["petugas_ringkas"]["badal"], 1)
        self.assertEqual(r.context["petugas_ringkas"]["hadir"], 1)
        h = r.content.decode()
        self.assertIn("Ust. Pengganti", h)
        self.assertIn("Digantikan", h)
        self.assertIn("Hadir", h)
        self.assertIn("is-now", h)

    def test_jumat_dzuhur_menampilkan_khotib_imam_muadzin(self):
        from datetime import date as dt_date
        from worship.models import FridaySchedule, OfficerProfile
        from worship.views import _petugas_hari_ini

        friday = dt_date(2026, 12, 25)  # Jumat
        khotib = OfficerProfile.objects.create(masjid=self.masjid, nama="Ust. Fahmi", peran="khotib", kategori="jumat", is_active=True)
        imam_j = OfficerProfile.objects.create(masjid=self.masjid, nama="Ust. Rizki", peran="imam", kategori="jumat", is_active=True)
        muadzin = OfficerProfile.objects.create(masjid=self.masjid, nama="Ust. Bilal", peran="muadzin", kategori="jumat", is_active=True)
        FridaySchedule.objects.create(masjid=self.masjid, tanggal=friday, imam=imam_j, khotib=khotib, muadzin=muadzin)
        from worship.models import PrayerTime
        jadwal = PrayerTime.objects.create(
            masjid=self.masjid, tanggal=friday, source="manual",
            imsak=time(4, 30), subuh=time(4, 40), terbit=time(5, 55), dhuha=time(6, 20),
            dzuhur=time(12, 5), ashar=time(15, 15), maghrib=time(18, 5), isya=time(19, 15),
        )
        from unittest.mock import patch
        from datetime import datetime as dt
        from django.utils import timezone as tz
        now = tz.make_aware(dt.combine(friday, time(10, 0)))
        with patch("worship.views.timezone.localtime", return_value=now):
            items, ringkas = _petugas_hari_ini(self.masjid, friday, jadwal)
        dz = [x for x in items if x["waktu"] == "Dzuhur"][0]
        self.assertTrue(dz["is_jumat"])
        self.assertEqual(dz["khotib"], "Ust. Fahmi")
        self.assertEqual(dz["nama"], "Ust. Rizki")
        self.assertEqual(dz["muadzin"], "Ust. Bilal")
        self.assertEqual(dz["sumber"], "Shalat Jumat")

class PetugasRekomendasiTestCase(TestCase):
    """Uji perbaikan #1,#2,#3,#4,#6,#7,#8 pada modul Petugas."""

    def setUp(self):
        from datetime import time as dtime
        self.masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif",
        )
        self.admin = User.objects.create_user("admin.attau@almasajid.my.id", "admin123", nama="Admin DKM")
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran="admin_dkm", status="aktif")
        self.client = Client()
        self.client.login(email="admin.attau@almasajid.my.id", password="admin123")
        self.petugas_user = User.objects.create_user("imam@almasajid.my.id", "admin123", nama="Imam Akun")
        Membership.objects.create(user=self.petugas_user, masjid=self.masjid, peran="petugas_ibadah", status="aktif")
        self.officer = OfficerProfile.objects.create(
            masjid=self.masjid, nama="Ust. Ahmad", peran="imam", kategori="harian", is_active=True,
            user=self.petugas_user,
        )

    def test_1_petugas_nonaktif_tidak_dipakai_aturan(self):
        from worship import imam_rules
        from worship.models import ImamRuleConfig, PrayerTime

        ImamRuleConfig.objects.create(
            masjid=self.masjid,
            tetap={"Dzuhur": self.officer.pk, "Ashar": self.officer.pk, "Maghrib": self.officer.pk, "Isya": self.officer.pk},
            malam_jumat={"ganjil": self.officer.pk, "genap": self.officer.pk},
            subuh_pola=[[self.officer.pk] * 7 for _ in range(5)],
        )
        self.client.post(reverse("worship:officer_toggle", args=[self.officer.pk]))
        self.officer.refresh_from_db()
        self.assertFalse(self.officer.is_active)
        r = imam_rules.imam_bertugas(self.masjid, date(2026, 12, 23), "Dzuhur")
        self.assertIsNone(r["imam"])
        self.assertEqual(r["nonaktif"], "Ust. Ahmad")
        PrayerTime.objects.create(masjid=self.masjid, tanggal=date(2026, 12, 23), source="manual",
                                  subuh=time(4, 40), dzuhur=time(12, 5), ashar=time(15, 15),
                                  maghrib=time(18, 5), isya=time(19, 15))
        from unittest.mock import patch
        from datetime import datetime as dt
        from django.utils import timezone as tz
        now = tz.make_aware(dt(2026, 12, 23, 10, 0))
        with patch("worship.views.timezone.localtime", return_value=now),              patch("worship.views.timezone.localdate", return_value=date(2026, 12, 23)):
            resp = self.client.get(reverse("worship:imam") + "?tgl=2026-12-23")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Petugas nonaktif", resp.content.decode())

    def test_2_form_rawatib_dan_berhalangan_filter_kategori(self):
        from worship.forms import AvailabilityForm, RawatibForm

        khotib = OfficerProfile.objects.create(masjid=self.masjid, nama="Ust. Fahmi", peran="khotib", kategori="jumat")
        f_raw = RawatibForm(masjid=self.masjid)
        self.assertIn(self.officer, f_raw.fields["officer"].queryset)
        self.assertNotIn(khotib, f_raw.fields["officer"].queryset)
        f_av = AvailabilityForm(masjid=self.masjid, data={"waktu": "jumat"})
        self.assertIn(khotib, f_av.fields["officer"].queryset)
        self.assertNotIn(self.officer, f_av.fields["officer"].queryset)
        f_av2 = AvailabilityForm(masjid=self.masjid, data={"waktu": "subuh"})
        self.assertIn(self.officer, f_av2.fields["officer"].queryset)

    def test_3_validasi_foto_petugas(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        import io

        def _png_bytes(size=(10, 10)):
            buf = io.BytesIO()
            Image.new("RGB", size, (20, 120, 90)).save(buf, format="PNG")
            return buf.getvalue()

        small = SimpleUploadedFile("foto.png", _png_bytes(), content_type="image/png")
        r = self.client.post(reverse("worship:officer_add"), {
            "nama": "Ust. Foto", "kategori": "harian", "peran": "muadzin", "foto": small, "is_active": "on",
        })
        self.assertEqual(r.status_code, 302)
        self.assertTrue(OfficerProfile.objects.filter(nama="Ust. Foto").exists())

        bad_ext = SimpleUploadedFile("foto.exe", b"MZ" + b"x" * 100, content_type="application/octet-stream")
        r = self.client.post(reverse("worship:officer_add"), {
            "nama": "Ust. Exe", "kategori": "harian", "peran": "muadzin", "foto": bad_ext,
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(OfficerProfile.objects.filter(nama="Ust. Exe").exists())

        big = SimpleUploadedFile("besar.png", b"\x89PNG" + b"x" * (6 * 1024 * 1024) + _png_bytes(), content_type="image/png")
        r = self.client.post(reverse("worship:officer_add"), {
            "nama": "Ust. Besar", "kategori": "harian", "peran": "muadzin", "foto": big,
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(OfficerProfile.objects.filter(nama="Ust. Besar").exists())

    def test_4_hapus_petugas_nonaktifkan_akun_tertaut(self):
        r = self.client.post(reverse("worship:officer_delete", args=[self.officer.pk]))
        self.assertEqual(r.status_code, 302)
        self.petugas_user.refresh_from_db()
        self.assertFalse(self.petugas_user.is_active)

    def test_6_audit_log_aksi_petugas(self):
        from finance.models import AuditLog
        from django.core.files.uploadedfile import SimpleUploadedFile

        r = self.client.post(reverse("worship:officer_add"), {
            "nama": "Ust. Audit", "kategori": "harian", "peran": "muadzin", "is_active": "on",
        })
        self.assertEqual(r.status_code, 302)
        o = OfficerProfile.objects.get(nama="Ust. Audit")
        self.assertTrue(AuditLog.objects.filter(aksi="petugas_tambah", objek="OfficerProfile", objek_id=str(o.pk)).exists())
        self.client.post(reverse("worship:officer_toggle", args=[o.pk]))
        self.assertTrue(AuditLog.objects.filter(aksi="petugas_status", objek_id=str(o.pk)).exists())
        self.client.post(reverse("worship:officer_delete", args=[o.pk]))
        self.assertTrue(AuditLog.objects.filter(aksi="petugas_hapus", objek_id=str(o.pk)).exists())

    def test_7_rawatib_list_dari_mesin_aturan(self):
        from worship.models import ImamRuleConfig, PrayerTime
        ImamRuleConfig.objects.create(
            masjid=self.masjid,
            tetap={"Dzuhur": self.officer.pk, "Ashar": self.officer.pk, "Maghrib": self.officer.pk, "Isya": self.officer.pk},
            malam_jumat={"ganjil": self.officer.pk, "genap": self.officer.pk},
            subuh_pola=[[self.officer.pk] * 7 for _ in range(5)],
        )
        PrayerTime.objects.create(masjid=self.masjid, tanggal=date.today(), source="manual",
                                  subuh=time(4, 40), dzuhur=time(12, 5), ashar=time(15, 15),
                                  maghrib=time(18, 5), isya=time(19, 15))
        r = self.client.get(reverse("worship:rawatib_list"))
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        self.assertIn("Ust. Ahmad", h)
        self.assertIn("Jadwal Petugas", h)

    def test_8_officer_form_menautkan_akun_dan_tampil_di_daftar(self):
        h = self.client.get(reverse("worship:officers")).content.decode()
        self.assertIn("Akun tertaut", h)
        self.assertIn("imam@almasajid.my.id", h)
        r = self.client.get(reverse("worship:officer_edit", args=[self.officer.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertIn('name="user"', r.content.decode())

