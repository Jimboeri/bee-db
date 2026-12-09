"""Make thumbnails for pictures stored before thumbnails existed (card 776).

    python manage.py make_thumbnails          # pictures with no thumbnail
    python manage.py make_thumbnails --all    # remake every thumbnail

New and replaced pictures get their thumbnail when they are saved, so this
is only needed once after deploying, or after changing THUMBNAIL_MAX.
"""

from django.core.management.base import BaseCommand  # type: ignore
from django.db.models import Q  # type: ignore

from beedb.models import Picture


class Command(BaseCommand):
    help = "Make thumbnails for pictures that don't have one."

    def add_arguments(self, parser):
        parser.add_argument(
            "--all",
            action="store_true",
            help="Remake every thumbnail, not just the missing ones.",
        )

    def handle(self, *args, **options):
        pictures = Picture.objects.order_by("id")
        if not options["all"]:
            pictures = pictures.filter(Q(thumbnail__isnull=True) | Q(thumbnail=""))
        made = failed = 0
        for pic in pictures.iterator():
            if pic.makeThumbnail():
                made += 1
            else:
                failed += 1
                self.stderr.write(f"No thumbnail for picture {pic.pk} ({pic.img.name})")
        self.stdout.write(f"Thumbnails made: {made}. Could not make: {failed}.")
