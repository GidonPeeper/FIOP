# Fiop in a container. Your data lives in /app/data: mount a folder
# there (docker-compose.yml does), or it is lost when the container is removed.
#
# The base image is named by its checksum, so a rebuild gets the same files
# (Dependabot proposes newer ones). Packages are installed from
# requirements.txt, which pins each one with a checksum.
FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HOME=/tmp XDG_CACHE_HOME=/tmp/cache
WORKDIR /app
COPY requirements.txt .
RUN pip install --require-hashes -r requirements.txt
COPY backend backend
COPY frontend frontend
COPY data/*.sample.* data/
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
# The app runs as an ordinary user, never as root (docker-entrypoint.sh).
RUN chmod 755 /usr/local/bin/docker-entrypoint.sh \
    && useradd --uid 10001 --user-group --no-create-home --home-dir /tmp --shell /usr/sbin/nologin fiop \
    && chown -R fiop:fiop /app/data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4)"]
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
