#!/usr/bin/env sh
set -eu

# A command was given (e.g. `docker compose run web python manage.py test`): run it.
if [ "$#" -gt 0 ]; then
    exec "$@"
fi

echo "Applying migrations..."
python manage.py migrate --noinput

if [ "${DJANGO_DEBUG:-}" = "True" ] || [ "${DJANGO_DEBUG:-}" = "true" ]; then
    echo "DEBUG mode: starting Django development server..."
    exec python manage.py runserver 0.0.0.0:8005
else
    echo "PRODUCTION mode: collecting static files..."
    # --clear: start from an empty folder, so no stale copy of a file can
    # be kept in place of the current one (card 950).
    python manage.py collectstatic --noinput --clear
    echo "PRODUCTION mode: starting Gunicorn..."
    # --timeout 120: photo uploads from a phone on weak mobile signal can
    # take longer than Gunicorn's default 30 s (card 775).
    # --no-control-socket: Gunicorn 25.1+ opens a local admin socket by
    # default; nothing here uses it, so leave it closed (card 935).
    exec gunicorn bee.wsgi:application --bind 0.0.0.0:8005 --workers 3 --timeout 120 \
        --no-control-socket
fi
