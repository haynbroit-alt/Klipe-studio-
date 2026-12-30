"""Module Flask additionnel : section « Clips du jour » pour Klipe Studio.

Ne modifie aucune route, donnée ni page existante de Klipe.
Expose uniquement /api/daily-clips et /daily-clips/*.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from flask import abort, request, send_file

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "daily_clips"
MANIFEST = DATA_DIR / "manifest.json"
UI_JS = ROOT / "daily_clips_ui.js"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = re.compile(r"^[a-z0-9-]+$")


def _read_manifest() -> dict:
    if not MANIFEST.is_file():
        return {
            "schedule_paris": "07:00",
            "model_id": "novarys-data/klipe-script-llm",
            "model_url": "https://huggingface.co/novarys-data/klipe-script-llm",
            "batches": [],
        }
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def install_daily_clips(app):
    @app.get("/api/daily-clips")
    def api_daily_clips():
        data = _read_manifest()
        batches = data.get("batches", [])
        today_batch = batches[0] if batches else None
        return {
            "schedule_paris": data.get("schedule_paris", "07:00"),
            "model_id": data.get("model_id", "novarys-data/klipe-script-llm"),
            "model_url": data.get("model_url", "https://huggingface.co/novarys-data/klipe-script-llm"),
            "today": today_batch,
            "batches": batches,
        }

    @app.get("/daily-clips/media/<day>/<clip_id>.mp4")
    def daily_clip_media(day: str, clip_id: str):
        if not DATE_RE.fullmatch(day) or not ID_RE.fullmatch(clip_id):
            abort(404)
        path = (DATA_DIR / day / f"{clip_id}.mp4").resolve()
        if not path.is_file() or not str(path).startswith(str(DATA_DIR.resolve())):
            abort(404)
        as_att = "download" in request.args
        return send_file(
            path,
            mimetype="video/mp4",
            conditional=True,
            as_attachment=as_att,
            download_name=f"Klipe-{day}-{clip_id[:28]}.mp4",
        )

    @app.get("/daily-clips/cover/<day>/<clip_id>.jpg")
    def daily_clip_cover(day: str, clip_id: str):
        if not DATE_RE.fullmatch(day) or not ID_RE.fullmatch(clip_id):
            abort(404)
        path = (DATA_DIR / day / f"{clip_id}.jpg").resolve()
        if not path.is_file() or not str(path).startswith(str(DATA_DIR.resolve())):
            abort(404)
        return send_file(path, mimetype="image/jpeg", max_age=3600)

    @app.get("/daily-clips/ui.js")
    def daily_clip_ui():
        if not UI_JS.is_file():
            abort(404)
        return send_file(UI_JS, mimetype="application/javascript", max_age=0)
