from django.db import migrations, models


def ganti_nama_aplikasi(apps, schema_editor):
    PlatformSetting = apps.get_model("platforms", "PlatformSetting")
    PlatformSetting.objects.filter(nama_aplikasi__in=["Masjid ku", "Masjid Ku"]).update(
        nama_aplikasi="Almasajid"
    )


def kembalikan_nama_lama(apps, schema_editor):
    PlatformSetting = apps.get_model("platforms", "PlatformSetting")
    PlatformSetting.objects.filter(nama_aplikasi="Almasajid").update(nama_aplikasi="Masjid ku")


class Migration(migrations.Migration):
    dependencies = [
        ("platforms", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(ganti_nama_aplikasi, kembalikan_nama_lama),
        migrations.AlterField(
            model_name="platformsetting",
            name="nama_aplikasi",
            field=models.CharField(default="Almasajid", max_length=100, verbose_name="Nama Aplikasi"),
        ),
    ]
