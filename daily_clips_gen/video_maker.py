"""Moteur de rendu vidéo 9:16 (720x1280) niveau créateur TikTok/Reels pour Klipe.

- Visuel réel 9:16 différent sur chaque beat (Z-Image-Turbo avec HF_TOKEN -> Wikimedia Commons -> jamais de fond noir)
- Ken Burns appliqué UNIQUEMENT à la photo, UI statique nette par-dessus (zéro recadrage des badges)
- Bannière d'accroche massive dès la première seconde
- Sous-titres karaoké mot par mot (mot actif surligné en vert lime #C5FC78)
- Voix ElevenLabs (with-timestamps) avec repli edge-tts
- Whoosh/impact sur chaque coupe + musique ambiante duckée par sidechain
"""
from __future__ import annotations

import asyncio
import base64
import json
import math
import os
import random
import re
import shutil
import struct
import subprocess
import tempfile
import urllib.parse
import urllib.request
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

WIDTH, HEIGHT = 720, 1280
FPS = 30

ELEVEN_VOICES = [
    ("TX3LPaxmHKxFdv7VOQHJ", "Liam (ElevenLabs)"),
    ("Xb7hH8MSUJpSbSDYk0k2", "Alice (ElevenLabs)"),
    ("JBFqnCBsd6RMkjVDRZzb", "George (ElevenLabs)"),
]

EDGE_VOICES = [
    "fr-FR-RemyMultilingualNeural",
    "fr-FR-VivienneMultilingualNeural",
    "fr-FR-HenriNeural",
]

ACCENTS = {
    "Science": (110, 226, 255),
    "Animaux": (197, 252, 120),
    "Astuces argent": (255, 212, 102),
    "Curiosités": (214, 156, 255),
}

STAGE_COLORS = {
    "ACCROCHE": (197, 252, 120),
    "OBSTACLE": (255, 118, 108),
    "MAIS…": (255, 206, 86),
    "C'EST POURQUOI…": (110, 226, 255),
    "RÉVÉLATION": (197, 252, 120),
}

SHOT_STYLES = [
    "Dramatic wide-angle cinematic photograph, volumetric lighting, high contrast",
    "Extreme macro close-up photography, razor-sharp detail, shallow depth of field",
    "Dynamic low-angle documentary shot, crisp motion feel, dramatic lighting",
    "Atmospheric studio close-up, rich deep shadows, golden rim light",
    "Epic aerial perspective photograph, National Geographic color grading",
    "Intimate dramatic close-up, moody lighting, ultra-realistic 8k photography",
]

_ZIMAGE_CLIENT = None
_WIKI_CACHE: dict[str, list[str]] = {}


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    p = _repo_root() / "fonts" / name
    if p.is_file():
        return ImageFont.truetype(str(p), size)
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)


def _probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def _get_eleven_key() -> str:
    k = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if k:
        return k
    p = Path("/home/box/.secrets/elevenlabs_api_key")
    if p.is_file():
        return p.read_text(encoding="utf-8").strip()
    return ""


def _chars_to_words(alignment: dict) -> list[tuple[float, float, str]]:
    chars = alignment.get("characters", [])
    starts = alignment.get("character_start_times_seconds", [])
    ends = alignment.get("character_end_times_seconds", [])
    words: list[tuple[float, float, str]] = []
    cur_chars: list[str] = []
    w_start: float | None = None
    w_end: float = 0.0
    for ch, s, e in zip(chars, starts, ends):
        if ch.isspace():
            if cur_chars and w_start is not None:
                words.append((w_start, max(w_start + 0.06, w_end), "".join(cur_chars)))
                cur_chars = []
                w_start = None
        else:
            if w_start is None:
                w_start = float(s)
            w_end = float(e)
            cur_chars.append(ch)
    if cur_chars and w_start is not None:
        words.append((w_start, max(w_start + 0.06, w_end), "".join(cur_chars)))
    return words


def _tts_elevenlabs(text: str, voice_id: str, out_mp3: Path) -> list[tuple[float, float, str]] | None:
    key = _get_eleven_key()
    if not key:
        return None
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps"
    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.45,
            "similarity_boost": 0.80,
            "style": 0.35,
            "use_speaker_boost": True, "speed": 1.12,
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"xi-api-key": key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    audio_b64 = data.get("audio_base64")
    if not audio_b64:
        return None
    out_mp3.write_bytes(base64.b64decode(audio_b64))
    align = data.get("normalized_alignment") or data.get("alignment") or {}
    return _chars_to_words(align)


async def _tts_edge(text: str, voice: str, out_mp3: Path, rate: str = "+7%") -> list[tuple[float, float, str]]:
    import edge_tts

    comm = edge_tts.Communicate(text, voice=voice, rate=rate)
    words: list[tuple[float, float, str]] = []
    with out_mp3.open("wb") as f:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                f.write(chunk["data"])
            elif ctype == "WordBoundary":
                start = chunk["offset"] / 1e7
                dur = chunk["duration"] / 1e7
                words.append((start, start + dur, chunk["text"]))
    return words


def _synthesize_segments(segments: list[tuple[str, str]], tmp: Path, voice_idx: int):
    el_id, el_label = ELEVEN_VOICES[voice_idx % len(ELEVEN_VOICES)]
    edge_v = EDGE_VOICES[voice_idx % len(EDGE_VOICES)]
    if _get_eleven_key():
        try:
            out = []
            for idx, (stage, text) in enumerate(segments):
                mp3 = tmp / f"seg_{idx:02d}.mp3"
                words = _tts_elevenlabs(text, el_id, mp3)
                if words is None:
                    raise RuntimeError("empty_elevenlabs")
                out.append((idx, stage, text, mp3, words))
            return el_label, out
        except Exception as exc:
            print(f"[video_maker] ElevenLabs indisponible ({exc}), repli edge-tts…")

    async def _all_edge():
        out = []
        for idx, (stage, text) in enumerate(segments):
            mp3 = tmp / f"seg_{idx:02d}.mp3"
            words = await _tts_edge(text, edge_v, mp3)
            out.append((idx, stage, text, mp3, words))
        return out

    return edge_v, asyncio.run(_all_edge())


def _search_wikimedia_urls(query: str) -> list[str]:
    if query in _WIKI_CACHE:
        return _WIKI_CACHE[query]
    urls: list[str] = []
    try:
        params = urllib.parse.urlencode({
            "action": "query",
            "generator": "search",
            "gsrnamespace": "6",
            "gsrsearch": query,
            "gsrlimit": "15",
            "prop": "imageinfo",
            "iiprop": "url|mime|size",
            "iiurlwidth": "1080",
            "format": "json",
        })
        url = f"https://commons.wikimedia.org/w/api.php?{params}"
        req = urllib.request.Request(url, headers={"User-Agent": "KlipeStudio/1.0 (https://klipe-studio.onrender.com)"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for p in data.get("query", {}).get("pages", {}).values():
            infos = p.get("imageinfo", [])
            if not infos:
                continue
            info = infos[0]
            mime = info.get("mime", "")
            w = info.get("width", 0)
            h = info.get("height", 0)
            img_url = info.get("thumburl") or info.get("url")
            if mime in ("image/jpeg", "image/png", "image/webp") and img_url and w >= 500 and h >= 400:
                urls.append(img_url)
    except Exception:
        pass
    _WIKI_CACHE[query] = urls
    return urls


def _fetch_wikimedia_for_beat(queries: list[str], idx: int, out_path: Path) -> bool:
    pool: list[str] = []
    for q in queries:
        for u in _search_wikimedia_urls(q):
            if u not in pool:
                pool.append(u)
    if not pool:
        return False
    # Try distinct image per beat
    for offset in range(len(pool)):
        img_url = pool[(idx + offset) % len(pool)]
        try:
            ireq = urllib.request.Request(img_url, headers={"User-Agent": "KlipeStudio/1.0 (https://klipe-studio.onrender.com)"})
            with urllib.request.urlopen(ireq, timeout=15) as ir:
                raw = ir.read()
            if len(raw) > 15000:
                out_path.write_bytes(raw)
                # Verify Pillow can open it
                with Image.open(out_path) as im:
                    im.verify()
                return True
        except Exception:
            continue
    return False


def _fetch_hf_zimage(prompt: str, out_path: Path) -> bool:
    global _ZIMAGE_CLIENT
    try:
        from gradio_client import Client

        if _ZIMAGE_CLIENT is None:
            hf_tok = os.environ.get("HF_TOKEN") or None
            _ZIMAGE_CLIENT = Client("mcp-tools/z-image-turbo", token=hf_tok, verbose=False)
        res = _ZIMAGE_CLIENT.predict(
            prompt=prompt,
            resolution="720x1280 ( 9:16 )",
            seed=random.randint(1, 999999),
            steps=8,
            shift=3,
            random_seed=True,
            api_name="/generate",
        )
        src = res[0] if isinstance(res, (list, tuple)) else res
        if isinstance(src, dict):
            src = src.get("path") or src.get("url")
        if src and Path(str(src)).is_file():
            shutil.copyfile(str(src), out_path)
            return True
    except Exception:
        pass
    return False


def _resolve_beat_visual(
    script: dict,
    idx: int,
    stage: str,
    text: str,
    out_raw: Path,
    visuals_dir: Path | None,
) -> Path | None:
    if visuals_dir:
        for ext in ("webp", "jpg", "jpeg", "png"):
            cand = visuals_dir / f"seg_{idx:02d}.{ext}"
            if cand.is_file():
                return cand

    vprompts = script.get("visual_prompts") or []
    scene_desc = vprompts[idx] if idx < len(vprompts) else f"documentary scene about {script['topic']}"
    shot = SHOT_STYLES[idx % len(SHOT_STYLES)]
    prompt = f"{shot}, vertical 9:16 composition, {scene_desc}, photorealistic, vivid natural lighting, no text, no letters, no watermark"
    if _fetch_hf_zimage(prompt, out_raw):
        return out_raw

    wqueries = list(script.get("wiki_queries") or [])
    cat_fallback = {
        "Science": "science physics technology laboratory",
        "Animaux": "wildlife nature animal closeup",
        "Astuces argent": "euro banknotes finance smartphone banking",
        "Curiosités": "everyday object engineering macro design",
    }.get(script.get("category", ""), "documentary photography")
    wqueries.append(cat_fallback)
    if _fetch_wikimedia_for_beat(wqueries, idx, out_raw):
        return out_raw
    return None


def _wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], []
    for w in words:
        test = " ".join(cur + [w])
        if draw.textbbox((0, 0), test, font=font)[2] <= max_w or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


def _prepare_graded_photo(raw_img_path: Path | None, out_jpg: Path):
    """Prépare la photo 9:16 pure (sans UI) pour le mouvement Ken Burns."""
    if raw_img_path and raw_img_path.is_file():
        base = Image.open(raw_img_path).convert("RGB")
        base = ImageOps.fit(base, (WIDTH, HEIGHT), method=Image.Resampling.LANCZOS)
        base = ImageEnhance.Contrast(base).enhance(1.08)
        base = ImageEnhance.Color(base).enhance(1.12)
    else:
        base = Image.new("RGB", (WIDTH, HEIGHT), (16, 18, 28))
    base.save(out_jpg, quality=94)


def _render_ui_overlay(
    category: str,
    title: str,
    stage: str,
    step_idx: int,
    total_steps: int,
    out_png: Path,
    show_hook_title: bool = False,
):
    """Génère le calque RGBA statique (vignette + barre + badges + titre d'accroche) superposé APRÈS Ken Burns."""
    accent = ACCENTS.get(category, (197, 252, 120))
    ov = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)

    # Smooth top & bottom vignette
    for y in range(HEIGHT):
        alpha = 0
        if y < 320:
            t = 1.0 - (y / 320.0)
            alpha = int(175 * (t ** 1.35))
        elif y > 690:
            t = (y - 690) / (HEIGHT - 690)
            alpha = int(215 * (t ** 1.15))
        if alpha > 0:
            draw.line([(0, y), (WIDTH, y)], fill=(6, 7, 12, alpha))

    # Top progress bar
    draw.rectangle((0, 0, WIDTH, 8), fill=(22, 24, 34, 220))
    frac = max(0.06, min(1.0, (step_idx + 1) / max(1, total_steps)))
    draw.rectangle((0, 0, int(WIDTH * frac), 8), fill=(*accent, 255))

    # Category pill (top-left) + Stage badge (top-right) — safely inside margins
    f_pill = _font("Manrope-ExtraBold.ttf", 20)
    cat_txt = category.upper()
    cbb = draw.textbbox((0, 0), cat_txt, font=f_pill)
    cw, ch = cbb[2] - cbb[0] + 30, cbb[3] - cbb[1] + 16
    draw.rounded_rectangle((36, 48, 36 + cw, 48 + ch), radius=ch // 2, fill=(*accent, 255))
    draw.text((36 + 15, 48 + 6), cat_txt, font=f_pill, fill=(10, 12, 16, 255))

    st_col = STAGE_COLORS.get(stage, accent)
    sbb = draw.textbbox((0, 0), stage, font=f_pill)
    sw, sh = sbb[2] - sbb[0] + 30, sbb[3] - sbb[1] + 16
    sx = WIDTH - 36 - sw
    draw.rounded_rectangle((sx, 48, sx + sw, 48 + sh), radius=sh // 2, fill=(12, 14, 20, 225), outline=(*st_col, 255), width=2)
    draw.text((sx + 15, 48 + 6), stage, font=f_pill, fill=(*st_col, 255))

    if show_hook_title:
        f_title = _font("Anton-Regular.ttf", 56)
        lines = _wrap_lines(draw, title.upper(), f_title, WIDTH - 84)[:3]
        ty = 140
        draw.rounded_rectangle((42, ty - 18, 130, ty - 10), radius=4, fill=(*accent, 255))
        for line in lines:
            for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (0, 5)):
                draw.text((42 + dx, ty + dy), line, font=f_title, fill=(8, 9, 14, 240))
            draw.text((42, ty), line, font=f_title, fill=(252, 252, 255, 255))
            ty += 66

    ov.save(out_png)


def _render_cover(raw_img_path: Path | None, category: str, title: str, out_jpg: Path):
    accent = ACCENTS.get(category, (197, 252, 120))
    if raw_img_path and raw_img_path.is_file():
        base = Image.open(raw_img_path).convert("RGB")
        base = ImageOps.fit(base, (WIDTH, HEIGHT), method=Image.Resampling.LANCZOS)
        base = ImageEnhance.Contrast(base).enhance(1.08)
    else:
        base = Image.new("RGB", (WIDTH, HEIGHT), (14, 16, 26))

    ov = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    vd = ImageDraw.Draw(ov)
    for y in range(HEIGHT):
        if y > 540:
            t = (y - 540) / (HEIGHT - 540)
            vd.line([(0, y), (WIDTH, y)], fill=(6, 7, 12, int(230 * (t ** 1.1))))
    img = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
    draw = ImageDraw.Draw(img)

    f_pill = _font("Manrope-ExtraBold.ttf", 22)
    cat_txt = category.upper()
    cbb = draw.textbbox((0, 0), cat_txt, font=f_pill)
    cw, ch = cbb[2] - cbb[0] + 34, cbb[3] - cbb[1] + 18
    draw.rounded_rectangle((42, 54, 42 + cw, 54 + ch), radius=ch // 2, fill=accent)
    draw.text((42 + 17, 54 + 7), cat_txt, font=f_pill, fill=(10, 12, 16))

    f_title = _font("Anton-Regular.ttf", 64)
    lines = _wrap_lines(draw, title.upper(), f_title, WIDTH - 84)[:3]
    ty = 760
    draw.rounded_rectangle((42, ty - 20, 136, ty - 12), radius=4, fill=accent)
    for line in lines:
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (0, 5)):
            draw.text((42 + dx, ty + dy), line, font=f_title, fill=(8, 9, 14))
        draw.text((42, ty), line, font=f_title, fill=(252, 252, 255))
        ty += 74

    f_tag = _font("Manrope-ExtraBold.ttf", 22)
    tag = "CLIP DU JOUR · KLIPE"
    tbb = draw.textbbox((0, 0), tag, font=f_tag)
    tw = tbb[2] - tbb[0] + 36
    draw.rounded_rectangle((42, ty + 22, 42 + tw, ty + 68), radius=23, fill=(16, 18, 26), outline=accent, width=2)
    draw.text((60, ty + 32), tag, font=f_tag, fill=accent)
    img.save(out_jpg, quality=92)


def _generate_whoosh_sfx(out_wav: Path):
    sr = 44100
    dur = 0.28
    n = int(sr * dur)
    rng = random.Random(7)
    buf = bytearray()
    prev = 0.0
    for i in range(n):
        t = i / sr
        env = math.sin(math.pi * (t / dur)) ** 1.4
        freq = 115.0 * ((42.0 / 115.0) ** (t / dur))
        sub = 0.55 * math.sin(2 * math.pi * freq * t) * math.exp(-t * 11.0)
        noise = rng.uniform(-1.0, 1.0)
        alpha = 0.08 + 0.32 * math.sin(math.pi * (t / dur))
        prev = prev + alpha * (noise - prev)
        val = (sub + 0.45 * prev * env) * 0.42
        s = max(-32767, min(32767, int(val * 32767)))
        buf += struct.pack("<h", s)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(buf))


def _generate_ambient_music(duration_s: float, out_wav: Path, seed_idx: int = 0):
    sr = 44100
    n_samples = int((duration_s + 0.6) * sr)
    chords_bank = [
        [(146.83, 220.0, 261.63, 329.63), (116.54, 174.61, 220.0, 293.66), (130.81, 196.0, 261.63, 329.63), (110.0, 164.81, 220.0, 261.63)],
        [(130.81, 196.0, 246.94, 293.66), (110.0, 164.81, 220.0, 261.63), (98.0, 146.83, 196.0, 246.94), (116.54, 174.61, 220.0, 261.63)],
        [(164.81, 246.94, 293.66, 392.0), (130.81, 196.0, 246.94, 329.63), (146.83, 220.0, 261.63, 329.63), (123.47, 185.0, 246.94, 293.66)],
    ]
    chords = chords_bank[seed_idx % len(chords_bank)]
    chord_len = 2.8
    buf = bytearray()
    for i in range(n_samples):
        t = i / sr
        c_idx = int(t / chord_len) % len(chords)
        c_pos = (t % chord_len) / chord_len
        env = math.sin(math.pi * min(1.0, max(0.0, c_pos))) ** 0.4
        fb, f1, f2, f3 = chords[c_idx]
        beat_pulse = 0.65 + 0.35 * (max(0.0, math.sin(2 * math.pi * 1.867 * t)) ** 2)
        pad = (
            0.35 * math.sin(2 * math.pi * fb * t) * beat_pulse
            + 0.30 * math.sin(2 * math.pi * f1 * t)
            + 0.22 * math.sin(2 * math.pi * f2 * t)
            + 0.14 * math.sin(2 * math.pi * f3 * t)
        )
        fade_in = min(1.0, t / 0.6)
        fade_out = min(1.0, max(0.0, (duration_s - t) / 1.0))
        val = pad * env * fade_in * fade_out * 0.24
        sample = max(-32767, min(32767, int(val * 32767)))
        buf += struct.pack("<h", sample)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(buf))


def _fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _esc_ass(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


def _karaoke_events(words, fallback_text: str, seg_start: float, seg_dur: float):
    if not words:
        toks = fallback_text.split()
        step = seg_dur / max(1, len(toks))
        words = [(i * step, (i + 1) * step, w) for i, w in enumerate(toks)]
    events = []
    i = 0
    while i < len(words):
        grp = words[i:i + 3]
        for active_idx, (ws, we, _) in enumerate(grp):
            t_start = seg_start + ws
            if active_idx + 1 < len(grp):
                t_end = seg_start + max(we, grp[active_idx + 1][0])
            else:
                t_end = seg_start + max(we, ws + 0.18)
            parts = []
            for j, (_, _, wtxt) in enumerate(grp):
                clean = _esc_ass(wtxt.upper())
                if j == active_idx:
                    parts.append("{\\c&H0078FCC5&\\fscx108\\fscy108}" + clean + "{\\c&H00FFFFFF&\\fscx100\\fscy100}")
                else:
                    parts.append(clean)
            events.append((t_start, t_end, " ".join(parts)))
        i += 3
    return events


def _write_karaoke_ass(sub_events, out_ass: Path):
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Karaoke,Anton,58,&H00FFFFFF,&H0078FCC5,&H000A0A0E,&H96000000,0,0,0,0,100,100,1,0,1,5,3,5,46,46,80,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for s, e, txt in sub_events:
        if e <= s:
            continue
        lines.append(f"Dialogue: 0,{_fmt_ass_time(s)},{_fmt_ass_time(e)},Karaoke,,0,0,0,,{{\\an5\\pos(360,920)}}{txt}")
    out_ass.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _ken_burns_filter(idx: int, frames: int) -> str:
    mode = idx % 4
    if mode == 0:
        return f"zoompan=z='1+0.12*on/{frames}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={WIDTH}x{HEIGHT}:fps={FPS}"
    if mode == 1:
        return f"zoompan=z='1.12-0.11*on/{frames}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={WIDTH}x{HEIGHT}:fps={FPS}"
    if mode == 2:
        return f"zoompan=z='1.10':d={frames}:x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)':s={WIDTH}x{HEIGHT}:fps={FPS}"
    return f"zoompan=z='1.10':d={frames}:x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)':s={WIDTH}x{HEIGHT}:fps={FPS}"


def render_clip(
    script: dict,
    out_mp4: Path,
    out_cover: Path,
    voice_idx: int = 0,
    visuals_dir: Path | None = None,
) -> dict:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_cover.parent.mkdir(parents=True, exist_ok=True)

    segments: list[tuple[str, str]] = [("ACCROCHE", script["hook"])]
    for b in script["beats"]:
        segments.append(("OBSTACLE", b["obstacle"]))
        segments.append(("MAIS…", b["mais"]))
        segments.append(("C'EST POURQUOI…", b["pourquoi"]))
    segments.append(("RÉVÉLATION", script["reveal"]))

    tmp = Path(tempfile.mkdtemp(prefix="klipe_pro_"))
    try:
        voice_label, tts_results = _synthesize_segments(segments, tmp, voice_idx)

        pause_s = 0.14
        pause_wav = tmp / "pause.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", str(pause_s), str(pause_wav)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        whoosh_wav = tmp / "whoosh.wav"
        _generate_whoosh_sfx(whoosh_wav)

        audio_parts: list[Path] = []
        video_parts: list[Path] = []
        sub_events: list[tuple[float, float, str]] = []
        cut_times_ms: list[int] = []
        cursor = 0.0
        first_raw_visual: Path | None = None

        for idx, stage, text, mp3, words in tts_results:
            wav = tmp / f"seg_{idx:02d}.wav"
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(mp3), "-ar", "44100", "-ac", "1", str(wav)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            dur = _probe_duration(wav)
            raw_vis = _resolve_beat_visual(script, idx, stage, text, tmp / f"raw_{idx:02d}.jpg", visuals_dir)
            if raw_vis is None:
                # Jamais d'écran noir en public : le lanceur sautera ce sujet.
                raise RuntimeError(f"aucun visuel trouvé pour le segment {idx} ({stage})")
            if idx == 0:
                first_raw_visual = raw_vis

            photo_jpg = tmp / f"photo_{idx:02d}.jpg"
            _prepare_graded_photo(raw_vis, photo_jpg)

            ui_png = tmp / f"ui_{idx:02d}.png"
            _render_ui_overlay(script["category"], script["title"], stage, idx, len(tts_results), ui_png, show_hook_title=(idx == 0))

            seg_total = dur + (pause_s if idx < len(tts_results) - 1 else 0.35)
            sub_events.extend(_karaoke_events(words, text, cursor, dur))
            if idx > 0:
                cut_times_ms.append(max(0, int((cursor - 0.08) * 1000)))
            cursor += seg_total

            # Ken Burns ONLY on photo_jpg, then static crisp UI overlaid on top!
            seg_mp4 = tmp / f"seg_{idx:02d}.mp4"
            frames = max(1, int(round(seg_total * FPS)))
            kb = _ken_burns_filter(idx, frames)
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-loop", "1", "-i", str(photo_jpg),
                    "-i", str(ui_png),
                    "-filter_complex", f"[0:v]{kb}[bg];[bg][1:v]overlay=0:0,format=yuv420p[v]",
                    "-map", "[v]",
                    "-t", f"{seg_total:.3f}",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                    "-an", str(seg_mp4),
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            video_parts.append(seg_mp4)
            audio_parts.append(wav)
            if idx < len(tts_results) - 1:
                audio_parts.append(pause_wav)

        _render_cover(first_raw_visual, script["category"], script["title"], out_cover)

        aud_list = tmp / "aud.txt"
        aud_list.write_text("\n".join(f"file '{p}'" for p in audio_parts) + "\n")
        voice_wav = tmp / "voice.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(aud_list), "-c", "copy", str(voice_wav)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        total_dur = _probe_duration(voice_wav) + 0.35

        vid_list = tmp / "vid.txt"
        vid_list.write_text("\n".join(f"file '{p}'" for p in video_parts) + "\n")
        raw_vid = tmp / "raw.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(vid_list), "-c", "copy", str(raw_vid)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

        music_wav = tmp / "music.wav"
        _generate_ambient_music(total_dur, music_wav, seed_idx=voice_idx)

        sfx_wav = tmp / "sfx.wav"
        if cut_times_ms:
            inputs = ["-f", "lavfi", "-i", f"anullsrc=r=44100:cl=mono:d={total_dur:.2f}"]
            fparts = []
            mix_labels = ["[0:a]"]
            for ci, ms in enumerate(cut_times_ms[:12], 1):
                inputs += ["-i", str(whoosh_wav)]
                fparts.append(f"[{ci}:a]adelay={ms}|{ms},volume=0.55[w{ci}]")
                mix_labels.append(f"[w{ci}]")
            fparts.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0[sfx]")
            subprocess.run(
                ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(fparts), "-map", "[sfx]", "-ar", "44100", "-ac", "1", str(sfx_wav)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        else:
            shutil.copyfile(pause_wav, sfx_wav)

        ass_path = tmp / "karaoke.ass"
        _write_karaoke_ass(sub_events, ass_path)
        fonts_dir = _repo_root() / "fonts"
        ass_esc = str(ass_path).replace(":", "\\:")
        fonts_esc = str(fonts_dir).replace(":", "\\:")

        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(raw_vid),
                "-i", str(voice_wav),
                "-i", str(music_wav),
                "-i", str(sfx_wav),
                "-filter_complex",
                f"[0:v]ass={ass_esc}:fontsdir={fonts_esc}[v];"
                f"[1:a]apad=pad_dur=0.35,loudnorm=I=-15:TP=-1.5:LRA=8,asplit=2[vmain][vsc];"
                f"[2:a]volume=0.30[mraw];"
                f"[mraw][vsc]sidechaincompress=threshold=0.02:ratio=6:attack=25:release=280[mduck];"
                f"[vmain][mduck][3:a]amix=inputs=3:duration=first:normalize=0[a]",
                "-map", "[v]", "-map", "[a]",
                "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                "-shortest",
                str(out_mp4),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

        return {
            "duration": round(_probe_duration(out_mp4), 1),
            "voice": voice_label,
            "size_bytes": out_mp4.stat().st_size,
            "width": WIDTH,
            "height": HEIGHT,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
