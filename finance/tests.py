from datetime import date
from decimal import Decimal

from django.test import TestCase, Client
from django.urls import reverse

from accounts.models import User
from finance.models import FundCategory, Transaction
from mosques.models import Masjid, Membership


class FinanceTestCase(TestCase):
    def setUp(self):
        self.masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif",
        )
        self.bendahara = User.objects.create_user("bendahara@almasajid.my.id", "admin123", nama="Bendahara")
        Membership.objects.create(user=self.bendahara, masjid=self.masjid, peran="bendahara", status="aktif")
        self.kategori = FundCategory.objects.create(masjid=self.masjid, nama="Infaq Jumat", jenis="donasi")
        self.client = Client()
        self.client.login(email="bendahara@almasajid.my.id", password="admin123")

    def test_transaction_create_via_view(self):
        r = self.client.post(reverse("finance:transaksi_tambah"), {
            "jenis": "masuk", "kategori": self.kategori.pk, "nominal": "150000",
            "tanggal": date.today().isoformat(), "metode": "tunai", "keterangan": "Infaq",
        })
        self.assertEqual(r.status_code, 302)
        t = Transaction.objects.get()
        self.assertEqual(t.nominal, Decimal("150000"))
        self.assertFalse(t.is_void)

    def test_void_requires_reason_and_marks_void(self):
        t = Transaction.objects.create(
            masjid=self.masjid, jenis="masuk", kategori=self.kategori,
            nominal=Decimal("100000"), tanggal=date.today(), created_by=self.bendahara,
        )
        r = self.client.post(reverse("finance:transaksi_void", args=[t.pk]), {"alasan": ""})
        self.assertEqual(r.status_code, 200)
        t.refresh_from_db()
        self.assertFalse(t.is_void)

        r = self.client.post(reverse("finance:transaksi_void", args=[t.pk]), {"alasan": "Salah input"})
        self.assertEqual(r.status_code, 302)
        t.refresh_from_db()
        self.assertTrue(t.is_void)
        self.assertEqual(t.void_reason, "Salah input")

    def test_dashboard_saldo_excludes_void(self):
        Transaction.objects.create(masjid=self.masjid, jenis="masuk", kategori=self.kategori,
                                   nominal=Decimal("500000"), tanggal=date.today())
        Transaction.objects.create(masjid=self.masjid, jenis="masuk", kategori=self.kategori,
                                   nominal=Decimal("999999"), tanggal=date.today(), is_void=True)
        r = self.client.get(reverse("finance:dashboard"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["saldo"], Decimal("500000"))

    def test_export_xlsx(self):
        Transaction.objects.create(masjid=self.masjid, jenis="masuk", kategori=self.kategori,
                                   nominal=Decimal("75000"), tanggal=date.today())
        r = self.client.get(reverse("finance:laporan_export", args=["xlsx"]))
        self.assertEqual(r.status_code, 200)
        self.assertIn("spreadsheetml", r["Content-Type"])

    def test_unit_tambah_creates_unit(self):
        r = self.client.post(reverse("finance:unit_tambah"), {
            "nama": "Unit Zakat", "jenis": "zakat", "deskripsi": "Pengelola zakat", "is_active": "on",
        })
        self.assertEqual(r.status_code, 302)
        self.assertTrue(self.masjid.units.filter(nama="Unit Zakat").exists())

    def test_anggaran_create_and_realisasi(self):
        from finance.models import Budget

        Transaction.objects.create(
            masjid=self.masjid, jenis="masuk", kategori=self.kategori,
            nominal=Decimal("100000"), tanggal=date.today(),
        )
        periode = date.today().replace(day=1)
        r = self.client.post(reverse("finance:anggaran_tambah"), {
            "kategori": self.kategori.pk, "jenis": "masuk",
            "periode": periode.isoformat(), "nominal": "200000", "catatan": "Target infaq",
        })
        self.assertEqual(r.status_code, 302)
        budget = Budget.objects.get()
        self.assertEqual(budget.periode.day, 1)

        r = self.client.get(reverse("finance:anggaran_list"), {"bulan": periode.strftime("%Y-%m")})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["rows"][0]["realisasi"], Decimal("100000"))
        self.assertEqual(r.context["rows"][0]["persen"], 50)

    def test_dana_summary_accessible(self):
        Transaction.objects.create(
            masjid=self.masjid, jenis="masuk", kategori=self.kategori,
            nominal=Decimal("250000"), tanggal=date.today(),
        )
        r = self.client.get(reverse("finance:dana_summary"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["saldo"], Decimal("250000"))

class DashboardKeuanganBaruTestCase(TestCase):
    """Dasbor Keuangan gaya baru: hero saldo, grafik 12 bulan, anggaran, komposisi, pengaturan."""

    def setUp(self):
        from mosques.models import MasjidUnit
        from finance.models import Budget

        self.masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif",
        )
        self.bendahara = User.objects.create_user("bendahara@almasajid.my.id", "admin123", nama="Bendahara")
        Membership.objects.create(user=self.bendahara, masjid=self.masjid, peran="bendahara", status="aktif")
        self.infaq = FundCategory.objects.create(masjid=self.masjid, nama="Infaq Jumat", jenis="donasi")
        self.ops = FundCategory.objects.create(masjid=self.masjid, nama="Operasional", jenis="operasional")
        self.unit = MasjidUnit.objects.create(masjid=self.masjid, nama="Badan Wakaf", deskripsi="Unit wakaf")
        today = date.today()
        self.today = today
        self.periode = today.replace(day=1)
        Transaction.objects.create(masjid=self.masjid, jenis="masuk", kategori=self.infaq, unit=self.unit,
                                   nominal=Decimal("1000000"), tanggal=today, metode="tunai")
        Transaction.objects.create(masjid=self.masjid, jenis="keluar", kategori=self.ops, unit=self.unit,
                                   nominal=Decimal("400000"), tanggal=today, metode="transfer")
        Budget.objects.create(masjid=self.masjid, kategori=self.ops, periode=self.periode, jenis="keluar",
                              nominal=Decimal("300000"))
        self.client = Client()
        self.client.login(email="bendahara@almasajid.my.id", password="admin123")

    def test_dashboard_konteks_baru_dan_tampilan(self):
        from django.utils import timezone as tz
        from unittest.mock import patch

        now = tz.make_aware(tz.datetime.combine(self.today, tz.datetime.min.time()))
        with patch("finance.views.timezone.localdate", return_value=self.today):
            r = self.client.get(reverse("finance:dashboard"))
        self.assertEqual(r.status_code, 200)
        ctx = r.context
        self.assertEqual(ctx["saldo"], Decimal("600000"))
        self.assertEqual(ctx["bulan_masuk"], Decimal("1000000"))
        self.assertEqual(ctx["bulan_keluar"], Decimal("400000"))
        self.assertEqual(ctx["bulan_saldo"], Decimal("600000"))
        self.assertEqual(len(ctx["chart"]), 12)
        self.assertEqual(ctx["total_masuk_12"], 1000000.0)
        self.assertEqual(ctx["total_keluar_12"], 400000.0)
        self.assertEqual(ctx["surplus_12"], 600000.0)
        # anggaran realisasi 400rb dari batas 300rb -> 133% -> over
        a = ctx["anggaran_rows"][0]
        self.assertEqual(a["nama"], "Operasional")
        self.assertEqual(a["pct"], 133)
        self.assertTrue(a["over"])
        self.assertEqual(a["bar_pct"], 100)
        # komposisi
        self.assertEqual(len(ctx["komposisi"]), 1)
        self.assertEqual(ctx["komposisi"][0]["nama"], "Infaq Jumat")
        self.assertEqual(ctx["komposisi"][0]["pct"], 100)
        self.assertIn("#042f24", ctx["donut_gradient"])
        self.assertIn("conic-gradient(", r.content.decode())
        h = r.content.decode()
        for css in ("Dasbor Keuangan", "bg-sage-100", "Saldo Kas Masjid", "Layanan Keuangan",
                    "Arus Kas 12 Bulan", "Anggaran Bulan Ini", "Komposisi Pemasukan", "Aksi Cepat"):
            self.assertIn(css, h)
        self.assertIn("melebihi", h)

    def test_laporan_tab_kategori_dan_unit(self):
        r = self.client.get(reverse("finance:laporan"), {"tab": "kategori"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("Rekap Dana per Kategori", r.content.decode())
        self.assertEqual(r.context["kategori_rows"][0]["nama"], "Infaq Jumat")
        r = self.client.get(reverse("finance:laporan"), {"tab": "unit"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("Rekap Dana per Unit", r.content.decode())
        self.assertEqual(r.context["unit_rows"][0]["nama"], "Badan Wakaf")

    def test_halaman_pengaturan_gabungan(self):
        r = self.client.get(reverse("finance:pengaturan"))
        self.assertEqual(r.status_code, 200)
        h = r.content.decode()
        self.assertIn("Pengaturan Keuangan", h)
        self.assertIn("Infaq Jumat", h)
        self.assertIn("Badan Wakaf", h)

    def test_tile_dashboard_mengarah_ke_pengaturan(self):
        r = self.client.get(reverse("finance:dashboard"))
        h = r.content.decode()
        self.assertIn(reverse("finance:pengaturan"), h)
        self.assertNotIn(reverse("finance:dana_summary"), h)

class WakafSplitTestCase(TestCase):
    """Pemisahan alur Keuangan Masjid vs Keuangan Wakaf (scope)."""

    def setUp(self):
        self.masjid = Masjid.objects.create(
            slug="attau-bah", nama="Masjid At-Taubah Anyar", kota="Serang",
            provinsi="Banten", status="aktif",
        )
        self.admin = User.objects.create_user("admin@almasajid.my.id", "admin123", nama="Admin")
        self.admin.is_platform_admin = True
        self.admin.save()
        Membership.objects.create(user=self.admin, masjid=self.masjid, peran="admin_dkm", status="aktif")
        self.b_wakaf = User.objects.create_user("bw@almasajid.my.id", "admin123", nama="Bendahara Wakaf")
        Membership.objects.create(user=self.b_wakaf, masjid=self.masjid, peran="bendahara_wakaf", status="aktif")
        self.b_masjid = User.objects.create_user("bm@almasajid.my.id", "admin123", nama="Bendahara Masjid")
        Membership.objects.create(user=self.b_masjid, masjid=self.masjid, peran="bendahara", status="aktif")
        self.kat_m = FundCategory.objects.create(masjid=self.masjid, scope="masjid", nama="Operasional", jenis="operasional")
        self.kat_w = FundCategory.objects.create(masjid=self.masjid, scope="wakaf", nama="Wakaf Uang", jenis="donasi")
        Transaction.objects.create(masjid=self.masjid, scope="masjid", kategori=self.kat_m, jenis="masuk",
                                   nominal=Decimal("700000"), tanggal=date.today(), metode="tunai")
        Transaction.objects.create(masjid=self.masjid, scope="wakaf", kategori=self.kat_w, jenis="masuk",
                                   nominal=Decimal("500000"), tanggal=date.today(), metode="tunai")

    def _client(self, user):
        c = Client()
        c.force_login(user)
        return c

    def test_isolasi_data_masarjid_wakaf(self):
        """Data masjid tidak bercampur dengan wakaf di list/dashboard/laporan."""
        c = self._client(self.admin)
        h_m = c.get(reverse("finance:transaksi_list")).content.decode()
        h_w = c.get(reverse("finance_wakaf:transaksi_list")).content.decode()
        self.assertIn("Rp 700.000", h_m)
        self.assertNotIn("Rp 500.000", h_m)
        self.assertIn("Rp 500.000", h_w)
        self.assertNotIn("Rp 700.000", h_w)

    def test_kategori_terpisah_per_scope(self):
        c = self._client(self.admin)
        h_w = c.get(reverse("finance_wakaf:kategori_list")).content.decode()
        h_m = c.get(reverse("finance:kategori_list")).content.decode()
        self.assertIn("Wakaf Uang", h_w)
        self.assertNotIn("Wakaf Uang", h_m)
        self.assertIn("Operasional", h_m)
        self.assertNotIn("Operasional", h_w)

    def test_bendahara_wakaf_hanya_akses_wakaf(self):
        c = self._client(self.b_wakaf)
        self.assertEqual(c.get(reverse("finance_wakaf:dashboard")).status_code, 200)
        self.assertEqual(c.get(reverse("finance:dashboard")).status_code, 403)
        self.assertEqual(c.get(reverse("finance:laporan")).status_code, 403)
        self.assertEqual(c.get(reverse("finance_wakaf:laporan")).status_code, 200)

    def test_bendahara_masjid_hanya_akses_masjid(self):
        c = self._client(self.b_masjid)
        self.assertEqual(c.get(reverse("finance:dashboard")).status_code, 200)
        self.assertEqual(c.get(reverse("finance_wakaf:dashboard")).status_code, 403)

    def test_transaksi_tersimpan_dengan_scope_url(self):
        c = self._client(self.b_wakaf)
        r = c.post(reverse("finance_wakaf:transaksi_tambah"), {
            "jenis": "masuk", "kategori": self.kat_w.pk, "nominal": "250000",
            "tanggal": "2026-12-23", "metode": "tunai", "keterangan": "Uji wakaf",
        })
        self.assertEqual(r.status_code, 302)
        t = Transaction.objects.get(masjid=self.masjid, keterangan="Uji wakaf")
        self.assertEqual(t.scope, "wakaf")
        self.assertEqual(t.kategori, self.kat_w)

    def test_nav_muncul_sesuai_hak(self):
        c = self._client(self.b_wakaf)
        h = c.get(reverse("finance_wakaf:dashboard")).content.decode()
        self.assertIn("/keuangan-wakaf/", h)
        c2 = self._client(self.b_masjid)
        h2 = c2.get(reverse("finance:dashboard")).content.decode()
        self.assertNotIn('href="/keuangan-wakaf/"', h2)

    def test_transaksi_edit_void_hanya_scope_sendiri(self):
        c = self._client(self.b_wakaf)
        t_m = Transaction.objects.get(masjid=self.masjid, scope="masjid")
        # wakaf tidak boleh mengubah/void transaksi masjid (404 karena filter scope)
        self.assertEqual(c.get(reverse("finance_wakaf:transaksi_void", args=[t_m.pk])).status_code, 404)

