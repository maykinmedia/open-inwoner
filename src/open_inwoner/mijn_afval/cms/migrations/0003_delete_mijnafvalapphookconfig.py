from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("mijn_afval_cms", "0002_create_default_config"),
    ]

    operations = [
        migrations.DeleteModel(
            name="MijnAfvalApphookConfig",
        ),
    ]
