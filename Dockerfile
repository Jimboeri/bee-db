# Web image: Django served by gunicorn (web-entrypoint.sh).
# Every Python package installs from a ready-built wheel (Pillow bundles its
# image libraries, psycopg[binary] bundles libpq), so no compilers or extra
# system packages are needed (card 937).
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
COPY . /code/
COPY web-entrypoint.sh /usr/local/bin/web-entrypoint.sh
RUN chmod +x /usr/local/bin/web-entrypoint.sh
WORKDIR /code/bee/
ENTRYPOINT ["/usr/local/bin/web-entrypoint.sh"]
