"""FixtureOnceRunner must only touch test databases it made. A run of
SimpleTestCase tests alone makes none, and it once cleared the real
database's content types and permissions."""

from django.contrib.auth.models import Permission  # type: ignore
from django.contrib.contenttypes.models import ContentType  # type: ignore
from django.test import TestCase  # type: ignore

from beedb.test.runner import FixtureOnceRunner


class FixtureOnceRunnerTests(TestCase):
    serialized_rollback = True

    def test_no_test_database_means_nothing_touched(self):
        cts = ContentType.objects.count()
        perms = Permission.objects.count()
        self.assertGreater(cts, 0)
        cfg = FixtureOnceRunner(verbosity=0).setup_databases(aliases=set())
        self.assertEqual(cfg, [])
        self.assertEqual(ContentType.objects.count(), cts)
        self.assertEqual(Permission.objects.count(), perms)
