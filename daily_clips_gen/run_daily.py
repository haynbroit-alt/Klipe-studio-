"""Lanceur quotidien : génère 3 nouveaux clips verticaux prêts à publier,
écrit daily_clips/<YYYY-MM-DD>/metadata.json + daily_clips/latest.json et met à jour manifest.json."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
from pathlib import Path
from zoneinfo import ZoneInfo

from daily_clips_gen.script_writer import DEFAULT_MODEL_ID, write_script
from daily_clips_gen.topics import CATEGORIES_ORDER, TOPIC_POOL
from daily_clips_gen.video_maker import render_clip

PARIS = ZoneInfo("Europe/Paris")
MAX_HISTORY_DAYS = 10


def _build_x_text(title: str, caption: str, hashtags: list[str]) -> str:
    tags = " ".join(hashtags[:3])
    base = f"{title} — {caption}".strip()
    cand = f"{base} {tags}".strip()
    if len(cand) <= 275:
        return cand
    budget = max(40, 274 - len(tags) - 2)
    return (base[:budget].rstrip(" .,;:-") + "… " + tags).strip()[:279]


def _slugify(text: str) -> str:
    s = text.lower()
    for a, b in (("éèêë", "e"), ("àâä", "a"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c")):
        for ch in a:
            s = s.replace(ch, b)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:42] or "clip"


def _load_manifest(manifest_path: Path) -> dict:
    if manifest_path.is_file():
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    return {
        "schedule_paris": "07:00",
        "model_id": DEFAULT_MODEL_ID,
        "model_url": f"https://huggingface.co/{DEFAULT_MODEL_ID}",
        "batches": [],
    }


def pick_topics(manifest: dict, day: datetime.date, count: int = 3) -> list[tuple[str, str]]:
    used_topics = set()
    for batch in manifest.get("batches", []):
        for clip in batch.get("clips", []):
            if clip.get("topic"):
                used_topics.add(clip["topic"].strip().lower())

    ordinal = day.toordinal()
    picked: list[tuple[str, str]] = []
    for i in range(count):
        cat = CATEGORIES_ORDER[(ordinal + i) % len(CATEGORIES_ORDER)]
        pool = TOPIC_POOL[cat]
        chosen = None
        for offset in range(len(pool)):
            cand = pool[(ordinal + offset) % len(pool)]
            if cand.strip().lower() not in used_topics:
                chosen = cand
                break
        if chosen is None:
            chosen = pool[(ordinal + i) % len(pool)]
        used_topics.add(chosen.strip().lower())
        picked.append((cat, chosen))
    return picked


def run_for_day(day_str: str | None = None, count: int = 3, force: bool = False, model_id: str | None = None) -> dict:
    root = Path(__file__).resolve().parent.parent
    out_root = root / "daily_clips"
    out_root.mkdir(parents=True, exist_ok=True)
    manifest_path = out_root / "manifest.json"
    manifest = _load_manifest(manifest_path)

    day = datetime.date.fromisoformat(day_str) if day_str else datetime.datetime.now(PARIS).date()
    day_iso = day.isoformat()

    existing_idx = next((i for i, b in enumerate(manifest["batches"]) if b["date"] == day_iso), None)
    if existing_idx is not None and not force:
        print(f"[run_daily] Lot déjà présent pour {day_iso} ({len(manifest['batches'][existing_idx]['clips'])} clips).")
        return manifest["batches"][existing_idx]

    day_dir = out_root / day_iso
    if day_dir.exists() and force:
        shutil.rmtree(day_dir)
    day_dir.mkdir(parents=True, exist_ok=True)

    # Robustesse : on tire plus de sujets que nécessaire ; un sujet qui échoue
    # (script invalide, rendu en erreur, durée hors 25–45 s) est sauté.
    selections = pick_topics(manifest, day, count=count * 2 + 2)
    clips = []
    idx = -1
    for attempt, (cat, topic) in enumerate(selections):
        if len(clips) >= count:
            break
        idx += 1
        print(f"[run_daily] ({len(clips) + 1}/{count}, essai {attempt + 1}) [{cat}] {topic}", flush=True)
        try:
            script = write_script(cat, topic, model_id=model_id)
        except Exception as exc:  # noqa: BLE001
            print(f"  -> SAUTÉ (script) : {exc}", flush=True)
            continue
        uid = hashlib.sha1(f"{day_iso}:{cat}:{topic}".encode()).hexdigest()[:10]
        slug = _slugify(script["title"])
        clip_id = f"{uid}-{slug}"
        mp4_path = day_dir / f"{clip_id}.mp4"
        cover_path = day_dir / f"{clip_id}.jpg"
        vdir = Path(os.environ["KLIPE_VISUALS_DIR"]) / str(idx) if os.environ.get("KLIPE_VISUALS_DIR") else None
        try:
            meta = render_clip(script, mp4_path, cover_path, voice_idx=idx, visuals_dir=vdir)
        except Exception as exc:  # noqa: BLE001
            print(f"  -> SAUTÉ (rendu) : {exc}", flush=True)
            continue
        if not (25.0 <= float(meta["duration"]) <= 45.0):
            print(f"  -> SAUTÉ (durée {meta['duration']}s hors 25–45 s)", flush=True)
            for pth in (mp4_path, cover_path):
                try:
                    pth.unlink()
                except FileNotFoundError:
                    pass
            continue
        full_caption = script["caption"] + "\n\n" + " ".join(script["hashtags"])
        x_text = _build_x_text(script["title"], script["caption"], script["hashtags"])
        clips.append({
            "id": clip_id,
            "date": day_iso,
            "category": cat,
            "topic": topic,
            "title": script["title"],
            "hook": script["hook"],
            "beats": script["beats"],
            "reveal": script["reveal"],
            "caption": script["caption"],
            "hashtags": script["hashtags"],
            "full_caption": full_caption,
            "description": full_caption,
            "x_text": x_text,
            "duration": meta["duration"],
            "voice": meta["voice"],
            "size_bytes": meta["size_bytes"],
            "script_engine": script["script_engine"],
            "mp4_path": f"daily_clips/{day_iso}/{clip_id}.mp4",
            "cover_path": f"daily_clips/{day_iso}/{clip_id}.jpg",
            "media_url": f"/daily-clips/media/{day_iso}/{clip_id}.mp4",
            "download_url": f"/daily-clips/media/{day_iso}/{clip_id}.mp4?download=1",
            "cover_url": f"/daily-clips/cover/{day_iso}/{clip_id}.jpg",
        })
        print(f"  -> OK {mp4_path.name} ({meta['duration']}s, {meta['size_bytes']//1024} Ko, {script['script_engine']}, {meta['voice']})", flush=True)

    batch = {
        "date": day_iso,
        "generated_at_paris": datetime.datetime.now(PARIS).isoformat(timespec="seconds"),
        "clips": clips,
    }
    if existing_idx is not None:
        manifest["batches"][existing_idx] = batch
    else:
        manifest["batches"].insert(0, batch)

    manifest["batches"].sort(key=lambda b: b["date"], reverse=True)
    kept = manifest["batches"][:MAX_HISTORY_DAYS]
    dropped = manifest["batches"][MAX_HISTORY_DAYS:]
    manifest["batches"] = kept
    manifest["model_id"] = DEFAULT_MODEL_ID
    manifest["model_url"] = f"https://huggingface.co/{DEFAULT_MODEL_ID}"
    manifest["schedule_paris"] = "07:00"

    for old in dropped:
        old_dir = out_root / old["date"]
        if old_dir.is_dir():
            shutil.rmtree(old_dir, ignore_errors=True)

    batch_meta = {
        "date": day_iso,
        "generated_at_paris": batch["generated_at_paris"],
        "platforms": ["youtube_shorts", "tiktok", "pinterest", "dailymotion", "x", "instagram"],
        "clips": [
            {
                "id": c["id"],
                "title": c["title"],
                "description": c["description"],
                "hashtags": c["hashtags"],
                "x_text": c["x_text"],
                "category": c["category"],
                "duration": c["duration"],
                "mp4_path": c["mp4_path"],
                "cover_path": c["cover_path"],
                "media_url": c["media_url"],
                "cover_url": c["cover_url"],
                "script_engine": c["script_engine"],
            }
            for c in clips
        ],
    }
    (day_dir / "metadata.json").write_text(json.dumps(batch_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_root / "latest.json").write_text(json.dumps(batch_meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[run_daily] Manifest + metadata.json + latest.json mis à jour ({len(kept)} jour(s)).", flush=True)
    return batch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=None, help="YYYY-MM-DD (défaut : aujourd'hui Paris)")
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--model", default=None)
    args = parser.parse_args()
    run_for_day(day_str=args.date, count=args.count, force=args.force, model_id=args.model)


if __name__ == "__main__":
    main()
