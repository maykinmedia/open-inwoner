from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("plugins", "0017_sanitize_prosemirror_link_hrefs"),
    ]

    operations = [
        migrations.RenameField(
            model_name="extendedcmslink",
            old_name="target",
            new_name="link_target",
        ),
    ]
