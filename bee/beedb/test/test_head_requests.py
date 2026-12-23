"""Card 947: no body in answer to a HEAD request.

Django's test client strips HEAD bodies itself, so these call Django's WSGI
handler directly, as Gunicorn does.
"""

import io
import os
import tempfile

from django.conf import settings  # type: ignore
from django.core.handlers.wsgi import WSGIHandler  # type: ignore
from django.http import FileResponse, HttpResponse  # type: ignore
from django.urls import resolve  # type: ignore
from django.test import RequestFactory, SimpleTestCase, TestCase  # type: ignore

from beedb.middleware import HeadNoBodyMiddleware


def wsgiCall(method, path):
    """(status line, headers, body bytes) from Django's WSGI app."""
    environ = RequestFactory()._base_environ(REQUEST_METHOD=method, PATH_INFO=path)
    environ["wsgi.input"] = io.BytesIO()
    got = {}

    def start_response(status, headers, exc_info=None):
        got["status"], got["headers"] = status, dict(headers)

    result = WSGIHandler()(environ, start_response)
    try:
        body = b"".join(result)
    finally:
        if hasattr(result, "close"):
            result.close()
    return got["status"], got["headers"], body


class HeadThroughWsgiTests(TestCase):
    serialized_rollback = True

    def test_head_page_has_no_body_but_keeps_length(self):
        getStatus, getHeaders, getBody = wsgiCall("GET", "/beedb/login/")
        self.assertTrue(getStatus.startswith("200"))
        self.assertGreater(len(getBody), 0)

        status, headers, body = wsgiCall("HEAD", "/beedb/login/")
        self.assertTrue(status.startswith("200"))
        self.assertEqual(body, b"")
        self.assertEqual(headers["Content-Length"], str(len(getBody)))
        self.assertEqual(headers["Content-Type"], getHeaders["Content-Type"])

    def test_get_still_has_body(self):
        status, headers, body = wsgiCall("GET", "/beedb/login/")
        self.assertEqual(headers["Content-Length"], str(len(body)))

    def test_head_media_file_has_no_body(self):
        # A photo is streamed by django.views.static.serve from this folder
        root = resolve("/media/x").kwargs["document_root"]
        os.makedirs(root, exist_ok=True)
        fd, path = tempfile.mkstemp(dir=root, suffix=".txt")
        self.addCleanup(os.remove, path)
        with os.fdopen(fd, "wb") as f:
            f.write(b"hello bees")
        status, headers, body = wsgiCall("HEAD", "/media/" + os.path.basename(path))
        self.assertTrue(status.startswith("200"))
        self.assertEqual(body, b"")
        self.assertEqual(headers["Content-Length"], "10")


class HeadNoBodyMiddlewareTests(SimpleTestCase):
    def _run(self, method, response):
        request = RequestFactory().generic(method, "/")
        return HeadNoBodyMiddleware(lambda r: response)(request)

    def test_head_empties_content(self):
        resp = HttpResponse(b"page")
        resp["Content-Length"] = "4"
        out = self._run("HEAD", resp)
        self.assertEqual(out.content, b"")
        self.assertEqual(out["Content-Length"], "4")

    def test_head_empties_streaming_content_and_closes_file(self):
        f = io.BytesIO(b"photo bytes")
        resp = FileResponse(f)
        out = self._run("HEAD", resp)
        self.assertEqual(b"".join(out.streaming_content), b"")
        self.assertEqual(out["Content-Length"], "11")
        out.close()
        self.assertTrue(f.closed)

    def test_get_untouched(self):
        out = self._run("GET", HttpResponse(b"page"))
        self.assertEqual(out.content, b"page")

    def test_first_middleware(self):
        self.assertEqual(
            settings.MIDDLEWARE[0], "beedb.middleware.HeadNoBodyMiddleware"
        )
