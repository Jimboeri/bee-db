import warnings

from django.apps import apps
from django.contrib.auth.management import create_permissions
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.management import create_contenttypes
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.test.runner import DiscoverRunner


class FixtureOnceRunner(DiscoverRunner):
    """Loads fixture3.json once into each test database."""

    # names without path if they're in app fixtures or FIXTURE_DIRS
    preload_fixtures = ("fixture3.json",)

    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        # A plain date or naive datetime saved in a DateTimeField is an error
        # in tests, not just a log line (card 948): use utils.localMidnight.
        warnings.filterwarnings(
            "error",
            message=r"DateTimeField .* received a naive datetime",
            category=RuntimeWarning,
        )

    def setup_databases(self, **kwargs):
        db_cfg = super().setup_databases(**kwargs)
        # Only the test databases Django just made. A run of SimpleTestCase
        # tests alone makes none, and the connections still point at the
        # real database: never clear or load anything there.
        aliases = [conn.alias for conn, *_ in db_cfg]
        # Load into each test DB (important if you use multiple DBs or parallel tests)
        for alias in aliases:
            # The fixture carries its own content types and permissions, with
            # fixed ids. Models added since it was made get content types from
            # migrate first and take some of those ids, so clear them, load
            # the fixture, then add back any the fixture doesn't have.
            Permission.objects.using(alias).all().delete()
            ContentType.objects.using(alias).all().delete()
            ContentType.objects.clear_cache()
            for fx in self.preload_fixtures:
                call_command("loaddata", fx, database=alias, verbosity=0)
            ContentType.objects.clear_cache()
            for app_config in apps.get_app_configs():
                create_contenttypes(app_config, verbosity=0, using=alias)
                create_permissions(app_config, verbosity=0, using=alias)
        return db_cfg
