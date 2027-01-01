from django.core.management.base import BaseCommand
from django.db import transaction
from accounts.models import User
from mosques.models import Masjid, MasjidUnit, Membership
from finance.models import FundCategory, Transaction
from worship.models import OfficerProfile
from datetime import date, timedelta
from decimal import Decimal


class Command(BaseCommand):
    help = "Seed superadmin + masjid demo dan data contoh untuk mencoba aplikasi."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="admin123", help="Kata sandi superadmin")
        parser.add_argument("--email", default="admin@almasajid.my.id", help="Email superadmin")

    @transaction.atomic
    def handle(self, *args, **options):
        email = options["email"]
        pw = options["password"]

        user, created = User.objects.get_or_create(
            email=email,
            defaults={"nama": "Superadmin Almasajid", "is_staff": True, "is_superuser": True,
                      "is_platform_admin": True, "is_active": True, "email_verified": True},
        )
        if created or not user.has_usable_password():
            user.set_password(pw)
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Superadmin dibuat/diatur: {email} / {pw}"))
        else:
            self.stdout.write(f"Superadmin sudah ada: {email}")

        masjid, created = Masjid.objects.get_or_create(
            slug="attau-bah",
            defaults={
                "nama": "Masjid At-Taubah Anyar",
                "alamat": "Jl. Raya Anyar, Serang",
                "kecamatan": "Kasemen",
                "kota": "Serang",
                "provinsi": "Banten",
                "lat": -6.0714,
                "lng": 105.9150,
                "zona_waktu": "Asia/Jakarta",
                "deskripsi": "Masjid demo untuk mencoba aplikasi Almasajid.",
                "kapasitas": 1000,
                "telepon": "0254-xxxxxx",
                "whatsapp": "0812xxxxxxxx",
                "email": "info@masjidattaubah.id",
                "status": "aktif",
            },
        )
        if created:
            MasjidUnit.objects.create(masjid=masjid, nama="Badan Wakaf", deskripsi="Unit wakaf default milik masjid")
            self.stdout.write(self.style.SUCCESS(f"Masjid dibuat: {masjid.nama}"))
        else:
            self.stdout.write(f"Masjid sudah ada: {masjid.nama}")

        admin, admin_created = User.objects.get_or_create(
            email="admin.attau@almasajid.my.id",
            defaults={"nama": "Admin At-Taubah", "is_active": True},
        )
        if admin_created or not admin.has_usable_password():
            admin.set_password(pw)
            admin.save()
            self.stdout.write(self.style.SUCCESS(f"Admin DKM dibuat: admin.attau@almasajid.my.id / {pw}"))
        Membership.objects.get_or_create(
            user=admin, masjid=masjid, peran="admin_dkm", status="aktif", undangan_diterima=True,
        )

        bendahara, bendahara_created = User.objects.get_or_create(
            email="bendahara.attau@almasajid.my.id",
            defaults={"nama": "Bendahara DKM", "is_active": True},
        )
        if bendahara_created or not bendahara.has_usable_password():
            bendahara.set_password(pw)
            bendahara.save()
            self.stdout.write(self.style.SUCCESS(f"Bendahara dibuat: bendahara.attau@almasajid.my.id / {pw}"))
        Membership.objects.get_or_create(
            user=bendahara, masjid=masjid, peran="bendahara", status="aktif", undangan_diterima=True,
        )

        for nama, jenis in [
            ("Infaq Jumat", "donasi"), ("Infaq Kotak", "donasi"), ("Zakat", "donasi"),
            ("Shodaqoh", "donasi"), ("Wakaf", "donasi"), ("Qurban", "donasi"),
            ("Donasi Umum", "donasi"), ("Operasional", "operasional"), ("Renovasi", "operasional"),
            ("Lain-lain", "lainnya"),
        ]:
            FundCategory.objects.get_or_create(
                masjid=masjid, scope="masjid", nama=nama, defaults={"jenis": jenis}
            )

        # Bendahara Wakaf (akun & keanggotaan dibuat superadmin, bukan self-register)
        wakaf_bend, wakaf_created = User.objects.get_or_create(
            email="bendahara.wakaf@almasajid.my.id",
            defaults={"nama": "Bendahara Wakaf At-Taubah", "is_active": True},
        )
        if wakaf_created or not wakaf_bend.has_usable_password():
            wakaf_bend.set_password(pw)
            wakaf_bend.save()
            self.stdout.write(self.style.SUCCESS(f"Bendahara Wakaf dibuat: bendahara.wakaf@almasajid.my.id / {pw}"))
        Membership.objects.get_or_create(
            user=wakaf_bend, masjid=masjid, peran="bendahara_wakaf", status="aktif", undangan_diterima=True,
        )

        # Kategori dana khusus lingkungan Wakaf (scope="wakaf")
        for nama, jenis in [
            ("Wakaf Uang", "donasi"),
            ("Wakaf Produktif", "donasi"),
            ("Penyaluran Wakaf", "operasional"),
            ("Operasional Wakaf", "operasional"),
            ("Lain-lain Wakaf", "lainnya"),
        ]:
            FundCategory.objects.get_or_create(
                masjid=masjid, scope="wakaf", nama=nama, defaults={"jenis": jenis}
            )

        kat = FundCategory.objects.filter(masjid=masjid)
        if kat.exists():
            base = date.today()
            Transaction.objects.create(
                masjid=masjid, jenis="masuk", kategori=kat.first(),
                nominal=Decimal("164850000"), tanggal=base,
                metode="tunai", keterangan="Infaq Jumat contoh",
                created_by=bendahara,
            )
            Transaction.objects.create(
                masjid=masjid, jenis="keluar", kategori=kat.filter(nama="Operasional").first(),
                nominal=Decimal("12500000"), tanggal=base - timedelta(days=5),
                metode="transfer", keterangan="Biaya operasional masjid",
                created_by=bendahara,
            )

        OfficerProfile.objects.get_or_create(
            masjid=masjid, nama="Ust. Ahmad Syafi'i", peran="imam",
            defaults={"kontak": "0812xxxxxxxx", "is_active": True, "kategori": "harian"},
        )
        OfficerProfile.objects.get_or_create(
            masjid=masjid, nama="Ust. Bilal Al-Bantani", peran="muadzin",
            defaults={"kontak": "0812yyyyyyyy", "is_active": True, "kategori": "jumat"},
        )

        from worship.models import FridaySchedule, ImamRuleConfig
        from worship import imam_rules

        for nama, peran, kontak, kategori in [
            ("H. Ust. Ahmad", "imam", "081200000001", "harian"),
            ("Ust. Masturi", "imam", "081200000002", "harian"),
            ("Ust. Nazmudin", "imam", "081200000003", "harian"),
            ("Ust. Deni", "imam", "081200000004", "harian"),
            ("Ust. Fathurohman", "imam", "081200000005", "harian"),
            ("Ust. Holil", "imam", "081200000006", "harian"),
            ("Ust. Dr. H. Fahmi", "khotib", "081200000011", "jumat"),
            ("Ust. H. Zainal Arifin", "khotib", "081200000012", "jumat"),
            ("Ust. Rizki Fauzan", "imam", "081200000013", "jumat"),
        ]:
            OfficerProfile.objects.get_or_create(
                masjid=masjid, nama=nama,
                defaults={"peran": peran, "kontak": kontak, "is_active": True, "kategori": kategori},
            )

        if not ImamRuleConfig.objects.filter(masjid=masjid).exists():
            cfg = imam_rules.get_config(masjid)
            self.stdout.write(self.style.SUCCESS("Aturan imam default dibuat."))

        officers = {o.nama: o for o in OfficerProfile.objects.filter(masjid=masjid)}
        khotib1 = officers.get("Ust. Dr. H. Fahmi")
        khotib2 = officers.get("Ust. H. Zainal Arifin") or khotib1
        imam_jumat = officers.get("Ust. Rizki Fauzan")
        muadzin = officers.get("Ust. Bilal Al-Bantani")
        today = date.today()
        friday = today + timedelta(days=(4 - today.weekday()) % 7)
        for i in range(6):
            tgl = friday + timedelta(weeks=i)
            kh = khotib1 if i % 2 == 0 else khotib2
            FridaySchedule.objects.get_or_create(
                masjid=masjid, tanggal=tgl,
                defaults={"imam": imam_jumat, "khotib": kh, "muadzin": muadzin, "catatan": "Contoh jadwal"},
            )
        # Naskah khutbah contoh (blok Arab/Indonesia)
        from worship.models import Khutbah
        from worship import khutbah_blocks as kb

        contoh_khutbah = [
            {
                "judul": "Memakmurkan Masjid, Membangun Umat", "penyusun": "Ust. Dr. H. Fahmi",
                "tanggal": today, "status": "terbit", "kategori": "jumat",
                "blocks": [
                    {"t": "h", "text": "Khutbah Pertama"},
                    {"t": "ar", "text": "الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ، وَالصَّلَاةُ وَالسَّلَامُ عَلَى أَشْرَفِ الْأَنْبِيَاءِ وَالْمُرْسَلِينَ، أَمَّا بَعْدُ."},
                    {"t": "id", "text": "Alhamdulillah, segala puji bagi Allah Rabb semesta alam. Shalawat dan salam semoga tercurah kepada Nabi Muhammad ﷺ. Amma ba'du."},
                    {"t": "h", "text": "Keutamaan Memakmurkan Masjid"},
                    {"t": "ayat", "ar": "إِنَّمَا يَعْمُرُ مَسَاجِدَ اللَّهِ مَنْ آمَنَ بِاللَّهِ وَالْيَوْمِ الْآخِرِ", "id": "Sesungguhnya yang memakmurkan masjid-masjid Allah hanyalah orang-orang yang beriman kepada Allah dan hari kemudian.", "ref": "QS. At-Taubah: 18"},
                    {"t": "id", "text": "Marilah kita menghidupkan masjid dengan shalat berjamaah, majelis ilmu, dan kegiatan sosial yang bermanfaat."},
                ],
            },
            {
                "judul": "Takwa Landasan Bermuamalah", "penyusun": "Ust. H. Zainal Arifin",
                "tanggal": today - timedelta(days=7), "status": "terbit", "kategori": "jumat",
                "blocks": [
                    {"t": "h", "text": "Khutbah Pertama"},
                    {"t": "ar", "text": "إِنَّ أَكْرَمَكُمْ عِنْدَ اللَّهِ أَتْقَاكُمْ"},
                    {"t": "id", "text": "Hadirin yang dirahmati Allah, sesungguhnya yang paling mulia di sisi Allah adalah yang paling bertakwa."},
                ],
            },
            {
                "judul": "Kurban, Ketundukan, dan Kepedulian", "penyusun": "Ust. Masturi",
                "tanggal": today - timedelta(days=30), "status": "terbit", "kategori": "ied",
                "blocks": [
                    {"t": "h", "text": "Khutbah Pertama"},
                    {"t": "ar", "text": "اللَّهُ أَكْبَرُ، اللَّهُ أَكْبَرُ، اللَّهُ أَكْبَرُ، وَلِلَّهِ الْحَمْدُ."},
                    {"t": "id", "text": "Idul Adha mengajarkan ketundukan total kepada Allah dan semangat berbagi kepada sesama melalui kurban."},
                ],
            },
            {
                "judul": "Khutbah Idul Fitri 1448 H", "penyusun": "Ust. Rizki Fauzan",
                "tanggal": today + timedelta(days=7), "status": "draft", "kategori": "ied",
                "blocks": [
                    {"t": "h", "text": "Pembuka"},
                    {"t": "id", "text": "Naskah khutbah Idul Fitri ini masih dalam tahap penyusunan oleh kontributor."},
                ],
            },
        ]
        for c in contoh_khutbah:
            if not Khutbah.objects.filter(masjid=masjid, judul=c["judul"]).exists():
                Khutbah.objects.create(
                    masjid=masjid, judul=c["judul"], penyusun=c["penyusun"], tanggal=c["tanggal"],
                    status=c["status"], kategori=c["kategori"], isi_blok=c["blocks"],
                    isi_arab="\n\n".join(b["text"] for b in c["blocks"] if b["t"] == "ar"),
                    isi_indonesia="\n\n".join(b["text"] for b in c["blocks"] if b["t"] == "id"),
                )
        # Naskah kajian contoh (blok Arab/Indonesia)
        from worship.models import KajianEvent

        from datetime import datetime as _dt, time as _t
        contoh_kajian = [
            {
                "judul": "Rukun Wudhu dan Syarat Sahnya", "pemateri": "Ust. H. Zainal Arifin",
                "tanggal": today, "lokasi": "Aula Utama", "kategori": "fiqih", "status": "terbit",
                "blocks": [
                    {"t": "h", "text": "Pembuka"},
                    {"t": "ar", "text": "إِنَّمَا الْأَعْمَالُ بِالنِّيَّاتِ، وَإِنَّمَا لِكُلِّ امْرِئٍ مَا نَوَى"},
                    {"t": "id", "text": "Hadirin yang dirahmati Allah, hadits ini menjadi dasar pentingnya niat dalam setiap amal ibadah."},
                    {"t": "h", "text": "Rukun Wudhu"},
                    {"t": "ayat", "ar": "يَا أَيُّهَا الَّذِينَ آمَنُوا إِذَا قُمْتُمْ إِلَى الصَّلَاةِ فَاغْسِلُوا وُجُوهَكُمْ وَأَيْدِيَكُمْ إِلَى الْمَرَافِقِ", "id": "Hai orang-orang yang beriman, apabila kamu hendak mengerjakan shalat, maka basuhlah mukamu dan tanganmu sampai dengan siku.", "ref": "QS. Al-Ma'idah: 6"},
                    {"t": "id", "text": "Wudhu memiliki enam rukun: niat, membasuh wajah, membasuh kedua tangan sampai siku, mengusap sebagian kepala, membasuh kedua kaki sampai mata kaki, dan tertib."},
                ],
            },
            {
                "judul": "Doa Sebelum Tidur dan Dzikir Malam", "pemateri": "Ust. Masturi",
                "tanggal": today - timedelta(days=7), "lokasi": "Aula Utama", "kategori": "doa", "status": "terbit",
                "blocks": [
                    {"t": "h", "text": "Doa Sebelum Tidur"},
                    {"t": "ar", "text": "بِسْمِكَ اللَّهُمَّ أَحْيَا وَبِسْمِكَ أَمُوتُ"},
                    {"t": "id", "text": "Ya Allah, dengan nama-Mu aku hidup dan dengan nama-Mu aku mati."},
                    {"t": "id", "text": "Mari kita membiasakan dzikir pagi dan petang agar hati senantiasa tenang."},
                ],
            },
            {
                "judul": "Adab Bermuamalah dalam Islam", "pemateri": "Ust. Deni",
                "tanggal": today - timedelta(days=14), "lokasi": "Serambi Masjid", "kategori": "lainnya", "status": "terbit",
                "blocks": [
                    {"t": "h", "text": "Pembuka"},
                    {"t": "ar", "text": "إِنَّ اللَّهَ يُحِبُّ التَّوَّابِينَ وَيُحِبُّ الْمُتَطَهِّرِينَ"},
                    {"t": "id", "text": "Allah menyukai orang-orang yang bertaubat dan menyukai orang-orang yang menyucikan diri."},
                ],
            },
            {
                "judul": "Doa-Do'a Harian Anak", "pemateri": "Ust. Rizki Fauzan",
                "tanggal": today + timedelta(days=7), "lokasi": "Aula Utama", "kategori": "doa", "status": "draft",
                "blocks": [
                    {"t": "h", "text": "Pembuka"},
                    {"t": "id", "text": "Draft kajian Do'a-Do'a harian masih disusun oleh kontributor."},
                ],
            },
        ]
        for c in contoh_kajian:
            if not KajianEvent.objects.filter(masjid=masjid, judul=c["judul"]).exists():
                KajianEvent.objects.create(
                    masjid=masjid, judul=c["judul"], pemateri=c["pemateri"],
                    mulai=_dt.combine(c["tanggal"], _t.min), lokasi=c["lokasi"],
                    kategori=c["kategori"], status=c["status"], isi_blok=c["blocks"],
                    deskripsi="\n\n".join(b["text"] for b in c["blocks"] if b["t"] == "id"),
                )
        self.stdout.write(self.style.SUCCESS("Seed selesai."))
