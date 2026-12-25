from django.db import migrations

# Titik observasi hilal pesisir Indonesia (acuan rukyat).
# Koordinat desimal (lat, lon), elevasi meter.
SITES = [
    ("Lhoknga, Aceh", "Aceh", 5.4833, 95.2333, 20),
    ("Ulee Lheue, Banda Aceh", "Aceh", 5.5667, 95.2833, 5),
    ("Sabang, Aceh", "Aceh", 5.8933, 95.3217, 15),
    ("Pantai Meulaboh, Aceh", "Aceh", 4.1333, 96.1167, 8),
    ("Pantai Cermin, Sumut", "Sumatera Utara", 3.6167, 98.7833, 6),
    ("Pantai Pandan, Sumut", "Sumatera Utara", 1.7333, 98.7833, 10),
    ("Tuapejat, Mentawai", "Sumatera Barat", -2.0333, 99.5833, 12),
    ("Pantai Padang, Sumbar", "Sumatera Barat", -0.9500, 100.3500, 5),
    ("Pantai Air Manis, Sumbar", "Sumatera Barat", -1.0167, 100.3833, 8),
    ("Pantai Bengkalis, Riau", "Riau", 1.4667, 102.1000, 5),
    ("Pantai Dumai, Riau", "Riau", 1.6833, 101.4500, 6),
    ("Pangkal Pinang, Babel", "Bangka Belitung", -2.1333, 106.1167, 10),
    ("Pantai Tanjung Kelayang, Babel", "Bangka Belitung", -2.5333, 107.6333, 8),
    ("Pantai Panjang, Bengkulu", "Bengkulu", -3.8000, 102.2500, 7),
    ("Pantai Padang Bai, Bali", "Bali", -8.5333, 115.5167, 5),
    ("Pantai Sanur, Bali", "Bali", -8.7000, 115.2667, 4),
    ("Pantai Uluwatu, Bali", "Bali", -8.8167, 115.0833, 15),
    ("Pantai Prapat, Bali", "Bali", -8.3833, 115.6333, 6),
    ("Pantai Kuta, Bali", "Bali", -8.7167, 115.1667, 4),
    ("Tanjung Kodok, Gresik", "Jawa Timur", -6.9000, 112.4167, 8),
    ("Pantai Kenjeran, Surabaya", "Jawa Timur", -7.2167, 112.7833, 4),
    ("Pantai Pasir Putih, Jatim", "Jawa Timur", -7.6833, 114.4500, 6),
    ("Pantai Payangan, Jember", "Jawa Timur", -8.5000, 113.7000, 10),
    ("Pantai Glagah, Yogyakarta", "DI Yogyakarta", -7.9167, 110.0667, 6),
    ("Pantai Baron, Yogyakarta", "DI Yogyakarta", -8.1333, 110.5333, 8),
    ("Pantai Parangtritis, Yogyakarta", "DI Yogyakarta", -8.0167, 110.3333, 5),
    ("Pantai Pangandaran, Jabar", "Jawa Barat", -7.6833, 108.6500, 5),
    ("Pantai Santolo, Jabar", "Jawa Barat", -7.6833, 107.6667, 8),
    ("Pantai Pelabuhan Ratu, Jabar", "Jawa Barat", -6.9833, 106.5333, 6),
    ("Ujung Kulon, Banten", "Banten", -6.7500, 105.2000, 10),
    ("Pantai Anyer, Banten", "Banten", -6.0833, 105.8833, 10),
    ("Pantai Carita, Banten", "Banten", -6.3000, 105.8333, 8),
    ("Pantai Tanjung Lesung, Banten", "Banten", -6.4667, 105.6667, 7),
    ("Pantai Cipatujah, Jabar", "Jawa Barat", -7.7333, 108.0333, 6),
    ("Pantai Marunda, DKI", "DKI Jakarta", -6.1000, 106.9500, 4),
    ("Pantai Indah Kapuk, DKI", "DKI Jakarta", -6.1000, 106.7333, 3),
    ("Pantai Kalianda, Lampung", "Lampung", -5.8667, 105.5500, 12),
    ("Pantai Marina, Lampung", "Lampung", -5.4500, 105.2500, 6),
    ("Pantai Pugung, Lampung", "Lampung", -5.6167, 104.8667, 8),
    ("Pantai Pulau Putri, Lampung", "Lampung", -5.6833, 105.1333, 7),
    ("Pantai Nongsa, Batam", "Kepulauan Riau", 1.1833, 104.1000, 6),
    ("Pantai Trikora, Bintan", "Kepulauan Riau", 1.0167, 104.5500, 8),
    ("Pantai Tanjungpinang", "Kepulauan Riau", 0.9167, 104.4500, 5),
    ("Pantai Kijing, Kalbar", "Kalimantan Barat", 0.5667, 108.9667, 8),
    ("Pantai Tanjungpura, Kalbar", "Kalimantan Barat", -0.0833, 109.1833, 6),
    ("Pantai Singkawang, Kalbar", "Kalimantan Barat", 0.9000, 108.9833, 7),
    ("Pantai Kariangau, Kaltim", "Kalimantan Timur", -1.1833, 116.8333, 8),
    ("Pantai Balikpapan, Kaltim", "Kalimantan Timur", -1.2833, 116.8333, 6),
    ("Pantai Tanjung Selor, Kaltara", "Kalimantan Utara", 2.8333, 117.3667, 5),
    ("Pantai Tarakan, Kaltara", "Kalimantan Utara", 3.3000, 117.5833, 6),
    ("Pantai Kotabaru, Kalsel", "Kalimantan Selatan", -3.2333, 116.2000, 7),
    ("Pantai Batulicin, Kalsel", "Kalimantan Selatan", -3.4500, 116.0000, 6),
    ("Pantai Tanjung Puting, Kalteng", "Kalimantan Tengah", -3.5500, 111.7833, 5),
    ("Pantai Sampit, Kalteng", "Kalimantan Tengah", -2.5333, 112.9500, 6),
    ("Pantai Makassar, Sulsel", "Sulawesi Selatan", -5.1333, 119.4000, 5),
    ("Pantai Losari, Sulsel", "Sulawesi Selatan", -5.1500, 119.4167, 4),
    ("Pantai Bulukumba, Sulsel", "Sulawesi Selatan", -5.5500, 120.2000, 8),
    ("Pantai Parepare, Sulsel", "Sulawesi Selatan", -4.0167, 119.6333, 6),
    ("Pantai Majene, Sulbar", "Sulawesi Barat", -3.5333, 118.9667, 7),
    ("Pantai Mamuju, Sulbar", "Sulawesi Barat", -2.6833, 118.8833, 6),
    ("Pantai Palu, Sulteng", "Sulawesi Tengah", -0.8833, 119.8667, 5),
    ("Pantai Poso, Sulteng", "Sulawesi Tengah", -1.3833, 120.7500, 8),
    ("Pantai Luwuk, Sulteng", "Sulawesi Tengah", -0.9500, 122.7833, 6),
    ("Pantai Bitung, Sulut", "Sulawesi Utara", 1.4333, 125.1833, 6),
    ("Pantai Manado, Sulut", "Sulawesi Utara", 1.4833, 124.8500, 5),
    ("Pantai Gorontalo", "Gorontalo", 0.5167, 123.0500, 6),
    ("Pantai Kendari, Sultra", "Sulawesi Tenggara", -3.9667, 122.5833, 6),
    ("Pantai Bau-Bau, Sultra", "Sulawesi Tenggara", -5.4667, 122.6167, 5),
    ("Pantai Ambon, Maluku", "Maluku", -3.7000, 128.1667, 5),
    ("Pantai Tual, Maluku", "Maluku", -5.6333, 132.7500, 6),
    ("Pantai Saumlaki, Maluku", "Maluku", -7.9833, 131.3000, 7),
    ("Pantai Ternate, Malut", "Maluku Utara", 0.7833, 127.3667, 6),
    ("Pantai Tobelo, Malut", "Maluku Utara", 1.7333, 128.0167, 7),
    ("Pantai Jayapura, Papua", "Papua", -2.5333, 140.7167, 6),
    ("Pantai Biak, Papua", "Papua", -1.1833, 136.0833, 5),
    ("Pantai Nabire, Papua", "Papua", -3.3500, 135.5000, 6),
    ("Pantai Manokwari, Papua Barat", "Papua Barat", -0.8667, 134.0833, 6),
    ("Pantai Sorong, Papua Barat", "Papua Barat", -0.8833, 131.2500, 5),
    ("Pantai Fakfak, Papua Barat", "Papua Barat", -2.9333, 132.3000, 7),
    ("Pantai Merauke, Papua", "Papua", -8.4833, 140.3833, 6),
    ("Pantai Kupang, NTT", "Nusa Tenggara Timur", -10.1667, 123.6000, 8),
    ("Pantai Nemberala, NTT", "Nusa Tenggara Timur", -10.9000, 122.8833, 6),
    ("Pantai Waingapu, NTT", "Nusa Tenggara Timur", -9.6500, 120.2667, 7),
    ("Pantai Ende, NTT", "Nusa Tenggara Timur", -8.8500, 121.6500, 6),
    ("Pantai Maumere, NTT", "Nusa Tenggara Timur", -8.6167, 122.2167, 7),
    ("Pantai Waikelo, NTT", "Nusa Tenggara Timur", -9.4667, 119.0500, 6),
    ("Pantai Mataram, NTB", "Nusa Tenggara Barat", -8.5833, 116.1167, 5),
    ("Pantai Senggigi, NTB", "Nusa Tenggara Barat", -8.5000, 116.0500, 6),
    ("Pantai Teluk Nara, NTB", "Nusa Tenggara Barat", -8.3500, 116.0833, 7),
    ("Pantai Sumbawa, NTB", "Nusa Tenggara Barat", -8.5000, 117.4333, 6),
    ("Pantai Bima, NTB", "Nusa Tenggara Barat", -8.4500, 118.7167, 7),
    ("Pantai Teluk Bima, NTB", "Nusa Tenggara Barat", -8.4333, 118.7000, 5),
    ("Pantai Kalabahi, NTT", "Nusa Tenggara Timur", -8.2167, 124.5167, 6),
    ("Pantai Pulau Rote, NTT", "Nusa Tenggara Timur", -10.7333, 123.1500, 8),
    ("Pantai Nabire, Papua", "Papua", -3.3167, 135.4833, 5),
    ("Pantai Serui, Papua", "Papua", -1.8833, 136.2333, 6),
    ("Pantai Ransiki, Papua Barat", "Papua Barat", -1.5000, 134.1667, 7),
    ("Pantai Bintuni, Papua Barat", "Papua Barat", -2.1167, 133.5167, 6),
    ("Pantai Teminabuan, Papua Barat", "Papua Barat", -1.4333, 132.0167, 7),
    ("Pantai Kaimana, Papua Barat", "Papua Barat", -3.6500, 133.7500, 8),
    ("Pantai Tual, Maluku", "Maluku", -5.6333, 132.7500, 7),
    ("Pantai Dobo, Maluku", "Maluku", -5.7333, 134.2167, 6),
    ("Pantai Saumlaki, Maluku", "Maluku", -7.9833, 131.3000, 7),
    ("Pantai Bandaneira, Maluku", "Maluku", -4.5333, 129.9000, 6),
    ("Pantai Pulau Buru, Maluku", "Maluku", -3.2500, 127.0833, 7),
]


def seed(apps, schema_editor):
    ObservationSite = apps.get_model("astronomy", "ObservationSite")
    if ObservationSite.objects.exists():
        return
    objs = []
    seen = set()
    urut = 0
    for nama, prov, lat, lon, elev in SITES:
        key = (nama, round(lat, 3), round(lon, 3))
        if key in seen:
            continue
        seen.add(key)
        urut += 1
        objs.append(ObservationSite(
            nama=nama, provinsi=prov, lat=lat, lon=lon,
            elevasi_m=elev, urutan=urut,
        ))
    ObservationSite.objects.bulk_create(objs)


def unseed(apps, schema_editor):
    ObservationSite = apps.get_model("astronomy", "ObservationSite")
    ObservationSite.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("astronomy", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
