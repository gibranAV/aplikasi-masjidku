from django.db import migrations

# Peta peran lama -> peran baru
LEGACY = {
    "admin_dkm": "ketua_dkm",
    "pengurus_ibadah": "ketua_agama",
}


def forwards(apps, schema_editor):
    Membership = apps.get_model("mosques", "Membership")
    Invitation = apps.get_model("mosques", "Invitation")
    for old, new in LEGACY.items():
        Membership.objects.filter(peran=old).update(peran=new)
        Invitation.objects.filter(peran=old, status="pending").update(peran=new)


def backwards(apps, schema_editor):
    Membership = apps.get_model("mosques", "Membership")
    Invitation = apps.get_model("mosques", "Invitation")
    for old, new in LEGACY.items():
        Membership.objects.filter(peran=new).update(peran=old)
        Invitation.objects.filter(peran=new, status="pending").update(peran=old)


class Migration(migrations.Migration):

    dependencies = [
        ("mosques", "0004_alter_invitation_peran_alter_membership_peran"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
