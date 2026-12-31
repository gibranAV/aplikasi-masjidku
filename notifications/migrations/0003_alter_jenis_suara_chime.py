from django.db import migrations, models


def adzan_ke_chime(apps, schema_editor):
    NotificationPreference = apps.get_model("notifications", "NotificationPreference")
    NotificationPreference.objects.filter(jenis_suara="adzan").update(jenis_suara="chime")


def chime_ke_adzan(apps, schema_editor):
    NotificationPreference = apps.get_model("notifications", "NotificationPreference")
    NotificationPreference.objects.filter(jenis_suara="chime").update(jenis_suara="adzan")


class Migration(migrations.Migration):
    dependencies = [
        ("notifications", "0002_notificationpreference"),
    ]

    operations = [
        migrations.RunPython(adzan_ke_chime, chime_ke_adzan),
        migrations.AlterField(
            model_name="notificationpreference",
            name="jenis_suara",
            field=models.CharField(
                choices=[("beep", "Beep lembut"), ("bell", "Nada lonceng"), ("chime", "Nada naik")],
                default="beep",
                max_length=10,
                verbose_name="Jenis suara",
            ),
        ),
    ]
