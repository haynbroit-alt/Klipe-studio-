FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core ca-certificates && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir Flask==3.1.3 gunicorn==23.0.0 cryptography==51.0.1 webauthn==2.8.0 Pillow==13.0.0 requests==2.34.2 google-auth==2.63.7
WORKDIR /app
COPY clips ./clips
COPY covers ./covers
COPY fonts ./fonts
COPY daily_clips ./daily_clips
COPY motion.py easy.html easy.py access.py google_login.py direct.py providers.py engine.py daily.py daily_clips.py daily_clips_ui.js server.py catalog.json index.html audience.py editorial.json public.html ./
USER 10001
CMD ["sh","-c","exec gunicorn --bind 0.0.0.0:${PORT:-10000} -w 1 --threads 4 --timeout 90 server:app"]
