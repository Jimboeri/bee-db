# Card 933: django-mailer was installed but never used (the background
# process sends email with apprise). The app is removed from
# INSTALLED_APPS, so drop its tables and forget its migrations here.
# Its tables were always empty. IF EXISTS keeps this safe on a database
# that never had them (e.g. a new test database).

from django.db import migrations

DROP = """
DROP TABLE IF EXISTS mailer_messagelog CASCADE;
DROP TABLE IF EXISTS mailer_message CASCADE;
DROP TABLE IF EXISTS mailer_dontsendentry CASCADE;
DELETE FROM django_migrations WHERE app = 'mailer';
"""


def removeContentTypes(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    ContentType.objects.filter(app_label="mailer").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("beedb", "0017_inspection_queen_fields"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [
        migrations.RunSQL(DROP, reverse_sql=migrations.RunSQL.noop),
        migrations.RunPython(removeContentTypes, migrations.RunPython.noop),
    ]
