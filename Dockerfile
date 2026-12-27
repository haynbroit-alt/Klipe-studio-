FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core ca-certificates && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir Flask==3.1.3 gunicorn==23.0.0
WORKDIR /app
COPY *.b64 ./
RUN for src in *.b64; do base64 -d "$src" > "${src%.b64}.mp4" || exit 1; done
COPY engine.py server.py catalog.json index.html ./
USER 10001
CMD ["sh","-c","exec gunicorn --bind 0.0.0.0:${PORT:-10000} -w 1 --threads 4 --timeout 90 server:app"]
