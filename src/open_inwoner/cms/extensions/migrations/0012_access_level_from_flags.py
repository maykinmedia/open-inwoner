from django.db import migrations

# the values of `AccessLevel`, frozen
LOGGED_IN = 10
VERIFIED = 20


def access_level_from_flags(apps, schema_editor):
    CommonExtension = apps.get_model("extensions", "CommonExtension")
    CommonExtension.objects.filter(requires_auth_bsn_or_kvk=True).update(
        access_level=VERIFIED
    )
    CommonExtension.objects.filter(
        requires_auth=True, requires_auth_bsn_or_kvk=False
    ).update(access_level=LOGGED_IN)


class Migration(migrations.Migration):
    dependencies = [
        ("extensions", "0011_commonextension_access_level"),
    ]

    operations = [
        migrations.RunPython(access_level_from_flags, migrations.RunPython.noop),
    ]
