"""Project middleware."""


def HeadNoBodyMiddleware(get_response):
    """Send no body in answer to a HEAD request (card 947).

    A HEAD request asks for a page's headers only. Django's development
    server drops the body itself, but under Gunicorn Django sends the whole
    page, and Gunicorn 27 drops it and logs "WSGI app sent body bytes on a
    no-body response" every time (uptime monitors use HEAD). The headers,
    Content-Length included, stay as they would be for a GET.

    Listed first in MIDDLEWARE, so it sees the finished response.
    """

    def middleware(request):
        response = get_response(request)
        if request.method == "HEAD":
            if response.streaming:
                # e.g. a photo from django.views.static.serve. The open file
                # is still closed when the server closes the response.
                response.streaming_content = []
            else:
                response.content = b""
        return response

    return middleware
