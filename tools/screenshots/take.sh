#!/usr/bin/env bash
# Card 749: rebuild the demo beekeeper, then retake the user-guide screenshots.
#
#   tools/screenshots/take.sh               every screenshot
#   tools/screenshots/take.sh colonies/     only names containing "colonies/"
#
# Needs the dev stack running (docker compose up) on BASE_URL.
# Screenshots are written to docs/img/<topic>/<name>.png.
set -euo pipefail

cd "$(dirname "$0")/../.."
BASE_URL=${BASE_URL:-http://localhost:8005}
IMAGE=bee-db-screenshots
JSON=tools/screenshots/.demo.json
EMAILS=tools/screenshots/.emails

cleanup() {
    # The web container writes these as root, so remove them from inside it.
    docker compose run --rm -T web rm -rf "/code/$JSON" "/code/$EMAILS" \
        >/dev/null 2>&1 || true
    rm -rf "$JSON" "$EMAILS" 2>/dev/null || true
    docker compose run --rm -T web python manage.py demo_data --end-sessions \
        >/dev/null 2>&1 || true
}
trap cleanup EXIT

# Headless Chromium + Playwright (cached after the first build).
docker build -q -t "$IMAGE" tools/screenshots >/dev/null

docker compose run --rm -T web python manage.py demo_data \
    --session "/code/$JSON" --emails "/code/$EMAILS"

docker run --rm --network host \
    --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$PWD:/repo" -w /repo \
    -e BASE_URL="$BASE_URL" -e DEMO_JSON="/repo/$JSON" \
    "$IMAGE" python tools/screenshots/shots.py "$@"
