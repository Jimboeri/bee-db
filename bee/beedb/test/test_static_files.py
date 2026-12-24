"""Card 950: collected static files must never be older copies of the app's.

bee/static/ (STATIC_ROOT) was once committed to git. collectstatic skips a
file whose copy in STATIC_ROOT doesn't look older, so prod kept serving the
committed copies of style.css and basic.js long after they changed.
"""

from pathlib import Path

from django.conf import settings  # type: ignore
from django.contrib.staticfiles import finders  # type: ignore
from django.test import SimpleTestCase  # type: ignore

REPO = Path(settings.BASE_DIR).parent


class StaticFilesTests(SimpleTestCase):
    def test_no_stale_copies_in_static_root(self):
        root = Path(settings.STATIC_ROOT)
        if not root.exists():
            return  # nothing collected: nothing stale
        stale = []
        for copy in root.rglob("*"):
            if not copy.is_file() or copy.suffix == ".gz":
                continue
            source = finders.find(copy.relative_to(root).as_posix())
            if source and Path(source).read_bytes() != copy.read_bytes():
                stale.append(str(copy.relative_to(root)))
        self.assertEqual(
            stale,
            [],
            "STATIC_ROOT holds out-of-date copies; delete bee/static/ "
            "(it is made by collectstatic and must not be committed)",
        )

    def test_static_root_is_not_committed(self):
        self.assertIn("bee/static/", (REPO / ".gitignore").read_text().splitlines())
        self.assertIn("bee/static/", (REPO / ".dockerignore").read_text().splitlines())

    def test_container_collects_into_an_empty_folder(self):
        entry = (REPO / "web-entrypoint.sh").read_text()
        self.assertIn("collectstatic --noinput --clear", entry)

    def test_map_picker_style_is_in_the_stylesheet(self):
        # The style prod was missing: without it the apiary map is 0 px tall.
        css = Path(finders.find("beedb/style.css")).read_text()
        self.assertIn("#ap_map_picker", css)
