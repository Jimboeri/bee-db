# Web image: Django served by gunicorn (web-entrypoint.sh).
# Every Python package installs from a ready-built wheel (Pillow bundles its
# image libraries, psycopg[binary] bundles libpq), so no compilers or extra
# system packages are needed (card 937).

# The user guide (card 952): built from docs/ here, and served by the web
# app at /docs/ (WhiteNoise), so it always matches the running version.
# mkdocs-app.yml leaves out the developer notes (card 953). Built with
# Zensical (card 954), pinned while it is before 1.0; keep the version the
# same as in .github/workflows/deploy-mkdocs.yml.
FROM python:3.14.5-slim AS docs
RUN pip install --no-cache-dir "zensical==0.1.8"
WORKDIR /src
COPY mkdocs.yml mkdocs-app.yml ./
COPY docs/ docs/
COPY overrides/ overrides/
RUN zensical build --strict --config-file mkdocs-app.yml && mv site /site

FROM python:3.14.5-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /code
# Security fixes released since the base image was built.
RUN apt-get update && apt-get -y upgrade && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /code/
# The base image's pip can lag behind its security fixes (card 933).
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt
# Only the app: the rest of the repository isn't needed to run it.
COPY bee/ /code/bee/
COPY --from=docs /site /code/bee/public/docs/
COPY web-entrypoint.sh /usr/local/bin/web-entrypoint.sh
RUN chmod +x /usr/local/bin/web-entrypoint.sh
WORKDIR /code/bee/
ENTRYPOINT ["/usr/local/bin/web-entrypoint.sh"]
