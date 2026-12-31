"""Rédacteur de scripts Klipe propulsé par le LLM distillé (novarys-data/klipe-script-llm),
avec passe de vérification factuelle et génération des prompts visuels par beat."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from pathlib import Path

DEFAULT_MODEL_ID = os.environ.get("KLIPE_LLM_MODEL", "novarys-data/klipe-script-llm")
SYSTEM_PROMPT = (
    "Tu es Klipe-LLM, spécialiste des scripts de vidéos verticales françaises (25 à 45 s). "
    "Tu suis toujours la structure exacte : accroche choc (< 3 s) + obstacle, puis "
    "« mais… » → « c'est pourquoi… » (2 à 3 fois), puis révélation finale. "
    "Réponds uniquement en JSON valide avec les clés : title, hook, beats "
    "(liste d'objets {obstacle, mais, pourquoi}), reveal, caption, hashtags (5 hashtags)."
)

_CACHED_MODEL = None
_CACHED_TOKENIZER = None


def _extract_json(text: str) -> dict | None:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?s*|s*```$", "", text, flags=re.DOTALL).strip()
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    m = re.search(r"{.*}", text, flags=re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return None


def spoken_text(script: dict) -> str:
    parts = [script["hook"].strip()]
    for b in script["beats"]:
        parts.append(b["obstacle"].strip())
        parts.append(b["mais"].strip())
        parts.append(b["pourquoi"].strip())
    parts.append(script["reveal"].strip())
    return " ".join(parts)


def validate_script(script: dict | None) -> tuple[bool, str]:
    if not isinstance(script, dict):
        return False, "not_dict"
    for k in ("title", "hook", "beats", "reveal", "caption", "hashtags"):
        if k not in script:
            return False, f"missing_{k}"
    if not isinstance(script["title"], str) or len(script["title"].strip()) < 5:
        return False, "bad_title"
    if not isinstance(script["hook"], str) or len(script["hook"].strip().split()) < 6:
        return False, "bad_hook"
    beats = script["beats"]
    if not isinstance(beats, list) or not (2 <= len(beats) <= 3):
        return False, "bad_beats_count"
    for b in beats:
        if not isinstance(b, dict):
            return False, "bad_beat"
        for bk in ("obstacle", "mais", "pourquoi"):
            if not isinstance(b.get(bk), str) or len(b[bk].strip()) < 8:
                return False, f"bad_{bk}"
        if not b["mais"].strip().lower().startswith("mais"):
            return False, "mais_prefix"
        pq = b["pourquoi"].strip().lower().replace("’", "'")
        if not pq.startswith("c'est pourquoi"):
            return False, "pourquoi_prefix"
    if not isinstance(script["reveal"], str) or len(script["reveal"].strip()) < 10:
        return False, "bad_reveal"
    if not isinstance(script["caption"], str) or len(script["caption"].strip()) < 10:
        return False, "bad_caption"
    if not isinstance(script["hashtags"], list) or len(script["hashtags"]) < 3:
        return False, "bad_hashtags"
    words = len(spoken_text(script).split())
    if not (45 <= words <= 135):
        return False, f"word_count_{words}"
    return True, "ok"


def _normalize_script(script: dict, category: str, topic: str, engine: str) -> dict:
    hashtags = []
    for h in script.get("hashtags", [])[:5]:
        h = str(h).strip()
        if h and not h.startswith("#"):
            h = "#" + h.lstrip("#")
        if h:
            hashtags.append(h)
    vp = script.get("visual_prompts")
    if not isinstance(vp, list):
        vp = []
    wk = script.get("wiki_queries")
    if not isinstance(wk, list):
        wk = []
    return {
        "category": category,
        "topic": topic,
        "title": script["title"].strip(),
        "hook": script["hook"].strip(),
        "beats": [
            {
                "obstacle": b["obstacle"].strip(),
                "mais": b["mais"].strip(),
                "pourquoi": b["pourquoi"].strip(),
            }
            for b in script["beats"][:3]
        ],
        "reveal": script["reveal"].strip(),
        "caption": script["caption"].strip(),
        "hashtags": hashtags,
        "visual_prompts": [str(x).strip() for x in vp if str(x).strip()],
        "wiki_queries": [str(x).strip() for x in wk if str(x).strip()],
        "script_engine": engine,
    }


def _load_distilled(model_path_or_id: str):
    global _CACHED_MODEL, _CACHED_TOKENIZER
    if _CACHED_MODEL is not None:
        return _CACHED_TOKENIZER, _CACHED_MODEL
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.set_num_threads(min(8, os.cpu_count() or 4))
    tok = AutoTokenizer.from_pretrained(model_path_or_id)
    dtype = torch.bfloat16 if hasattr(torch, "bfloat16") else torch.float32
    mod = AutoModelForCausalLM.from_pretrained(model_path_or_id, dtype=dtype)
    mod.eval()
    _CACHED_TOKENIZER, _CACHED_MODEL = tok, mod
    return tok, mod


def generate_with_distilled(category: str, topic: str, model_id: str | None = None) -> dict | None:
    model_ref = model_id or os.environ.get("KLIPE_LLM_PATH") or DEFAULT_MODEL_ID
    import torch

    tok, mod = _load_distilled(model_ref)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Catégorie : {category}\nSujet : {topic}"},
    ]
    prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tok(prompt, return_tensors="pt")
    for temp in (0.65, 0.45):
        with torch.no_grad():
            out = mod.generate(
                **inputs,
                max_new_tokens=420,
                do_sample=True,
                temperature=temp,
                top_p=0.9,
                repetition_penalty=1.08,
                pad_token_id=tok.eos_token_id,
            )
        gen = tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        parsed = _extract_json(gen)
        ok, _ = validate_script(parsed)
        if ok:
            return _normalize_script(parsed, category, topic, f"distilled:{DEFAULT_MODEL_ID}")
    return None


def _get_gemini_key() -> str:
    k = os.environ.get("GEMINI_API_KEY", "").strip()
    if k:
        return k
    p = Path("/home/box/.secrets/gemini_api_key")
    if p.is_file():
        return p.read_text(encoding="utf-8").strip()
    return ""


def _call_gemini_json(prompt: str) -> dict | None:
    key = _get_gemini_key()
    if not key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={key}"
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.65,
            "responseMimeType": "application/json",
            "maxOutputTokens": 1536,
        },
    }
    for attempt in range(4):
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=35) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            raw = data["candidates"][0]["content"]["parts"][0]["text"]
            return _extract_json(raw)
        except Exception:
            if attempt == 3:
                return None
            time.sleep(2 * (attempt + 1))
    return None



def _call_anthropic_json(prompt: str) -> dict | None:
    ak = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not ak:
        return None
    payload = {
        "model": "claude-haiku-4-5-20251001",
        "max_tokens": 1536,
        "temperature": 0.5,
        "messages": [{"role": "user", "content": prompt}],
    }
    try:
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=json.dumps(payload).encode("utf-8"),
            headers={"x-api-key": ak, "anthropic-version": "2023-06-01", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=35) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        return _extract_json(text)
    except Exception:
        return None

def _fact_check_and_enrich(draft: dict | None, category: str, topic: str) -> dict | None:
    """Vérifie chaque fait scientifique/pratique, corrige toute imprécision du petit modèle 0.5B,
    calibre la durée exacte (75-95 mots = 28-38 s) et crée un prompt visuel anglais par beat."""
    draft_txt = json.dumps(draft, ensure_ascii=False) if draft else "Aucun brouillon"
    prompt = f"""Tu es directeur éditorial d'une chaîne française virale (style National Geographic / Brut / Curio).
Un petit modèle distillé (0,5B) a produit ce brouillon structuré pour :
Catégorie : {category}
Sujet : {topic}
Brouillon du petit modèle : {draft_txt}

TA MISSION :
1. Garde la structure exacte (accroche < 3 s + 2 beats [obstacle -> Mais... -> C'est pourquoi...] + révélation finale).
2. VÉRIFIE CHAQUE FAIT : remplace toute erreur, imprécision ou mot inventé par des FAITS VRAIS, PRÉCIS ET SURPRENANTS, adaptés au public français (en euros et banques/lois françaises si c'est Astuces argent).
   RÈGLE ABSOLUE SUR LES CHIFFRES : n'écris un chiffre (pourcentage, montant, durée, multiple) QUE s'il est établi et retrouvable dans une source sérieuse (encyclopédie, étude publiée, organisme officiel). Aucun pourcentage d'économie, de réduction ou d'efficacité inventé, aucune moyenne en euros sans source, aucune promesse (« infaillible », « en moins de 3 secondes »). En cas de doute, formule sans chiffre. Pas d'exagération dans le titre, l'accroche ni la légende.
3. CALIBRE LA LONGUEUR : STRICTEMENT 62 à 80 mots parlés au total (pour durer 28 à 38 secondes à l'oral, jamais plus de 42 s ! Phrases courtes, percutantes, zéro blabla).
4. Ajoute :
   - "visual_prompts" : liste de EXACTEMENT 8 courtes descriptions photographiques EN ANGLAIS (1 pour hook, 3 pour beat 1 [obstacle, mais, pourquoi], 3 pour beat 2 [obstacle, mais, pourquoi], 1 pour reveal). Chaque prompt décrit UNIQUEMENT une scène photographique cinématique 9:16 ultra-précise, SANS AUCUN TEXTE ni mot ni chiffre dans l'image.
   - "wiki_queries" : liste de 3 mots-clés de recherche Wikimedia Commons en anglais (ex: "commercial airliner clouds", "jet engine", "cockpit altitude") pour trouver de vraies photos si besoin.

Réponds UNIQUEMENT en JSON valide avec les clés :
title, hook, beats (exactement 2 objets {{obstacle, mais, pourquoi}}), reveal, caption, hashtags (5 hashtags français), visual_prompts (8 chaînes anglaises), wiki_queries (3 chaînes anglaises)."""

    parsed = _call_gemini_json(prompt) or _call_anthropic_json(prompt)
    ok, _ = validate_script(parsed)
    if ok:
        eng = f"distilled:{DEFAULT_MODEL_ID}+factcheck" if draft else "teacher:gemini-3.5-flash-lite"
        return _normalize_script(parsed, category, topic, eng)
    return None


def write_script(category: str, topic: str, model_id: str | None = None) -> dict:
    """Écrit le script via le LLM distillé, puis passe par le contrôle factuel + prompts visuels."""
    draft = None
    try:
        draft = generate_with_distilled(category, topic, model_id=model_id)
    except Exception as exc:
        print(f"[script_writer] LLM distillé indisponible ({exc}), repli professeur…")

    enriched = _fact_check_and_enrich(draft, category, topic)
    if enriched is None:
        enriched = _fact_check_and_enrich(draft, category, topic)
    if enriched is not None:
        return enriched
    # Jamais de brouillon non vérifié en public : on lève, le lanceur passe au sujet suivant.
    raise RuntimeError(f"Impossible de générer un script valide pour {category} / {topic}")
