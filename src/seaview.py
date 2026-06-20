"""Schritt 4: Meerblick-Beurteilung (3-stufig: ja / moeglich / nein).

Pro geo-qualifiziertem Objekt wird der Meerblick beurteilt:
- LLM (via OpenRouter) liest Titel/Ort/Beschreibung (+ optional Fotos) und
  urteilt streng: echter Meerblick vs. nur Naehe zum Meer.
- Ein Keyword-Treffer ("vista mare", "meerblick", ...) ist ein zusaetzliches
  Signal.

Statt hart zu verwerfen, wird jedes Objekt GETAGGT und (per Default) behalten,
damit das Dashboard echte Treffer zeigt und nach Meerblick sortier-/filterbar
ist. Mit `seaview.require: true` werden nur bestaetigte ("ja") behalten.

Ohne OPENROUTER_API_KEY zaehlt nur der Keyword-Treffer (ja/nein).
"""
from __future__ import annotations

import json
import logging
import os
from typing import List, Optional, Tuple

import httpx

from .models import Listing

log = logging.getLogger(__name__)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def _keyword_hit(listing: Listing, keywords: List[str]) -> bool:
    text = f"{listing.title or ''} {listing.description or ''}".lower()
    return any(k in text for k in keywords)


def _parse_json(raw: str) -> dict:
    """Robust: Markdown-Fences entfernen und das JSON-Objekt extrahieren."""
    raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("kein JSON gefunden")
    return json.loads(raw[start:end + 1])


def _judge_with_llm(listing: Listing, model: str, use_vision: bool,
                    vision_photos: int = 4) -> Tuple[Optional[bool], str]:
    """(True/False/None, Begruendung). None = unklar (Fehler) -> kein Treffer erzwungen."""
    desc = (listing.description or "")[:2000]
    photos = listing.photos[:vision_photos] if (use_vision and listing.photos) else []
    vision_hint = (
        "Schau dir VOR ALLEM die Fotos an: ist auf einem Bild das Meer / der "
        "Horizont / die offene Kueste vom Objekt aus sichtbar?\n" if photos else "")
    prompt = (
        "Du pruefst ein italienisches Immobilien-Inserat auf MEERBLICK "
        "(Blick aufs Meer vom Haus, Terrasse oder Grundstueck aus, vista mare).\n"
        f"{vision_hint}"
        f"Titel: {listing.title}\nOrt: {listing.location}\n"
        f"Beschreibung: {desc}\n\n"
        'Antworte NUR mit JSON: {"seaview": true|false, "reason": "<max 12 Woerter, deutsch>"}. '
        "true NUR bei echtem Meerblick (Meer sichtbar), nicht bei blosser Naehe zum Meer."
    )

    content: list = [{"type": "text", "text": prompt}]
    for url in photos:
        content.append({"type": "image_url", "image_url": {"url": url}})

    headers = {
        "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
        "HTTP-Referer": "https://localhost/toskana-screen",
        "X-Title": "Toskana Immobilien-Screen",
    }
    payload = {"model": model, "max_tokens": 120, "temperature": 0,
               "messages": [{"role": "user", "content": content}]}

    last_err = None
    for attempt in range(2):  # ein Retry bei Parse-/Netzfehler
        try:
            resp = httpx.post(OPENROUTER_URL, headers=headers, json=payload, timeout=40)
            resp.raise_for_status()
            data = _parse_json(resp.json()["choices"][0]["message"]["content"])
            return bool(data.get("seaview")), str(data.get("reason", ""))[:120]
        except Exception as e:
            last_err = e
    log.warning("LLM-Meerblick-Check unklar (%s) – als 'moeglich' markiert.", last_err)
    return None, "LLM unklar"


def apply(listings: List[Listing], cfg: dict) -> List[Listing]:
    sv = cfg["seaview"]
    keywords = [k.lower() for k in sv.get("keywords", [])]
    use_llm = sv.get("use_llm", True) and bool(os.environ.get("OPENROUTER_API_KEY"))
    require = sv.get("require", False)  # nur bestaetigten Meerblick behalten?

    counts = {"ja": 0, "moeglich": 0, "nein": 0}
    kept: List[Listing] = []
    for l in listings:
        kw = _keyword_hit(l, keywords)
        if use_llm:
            verdict, reason = _judge_with_llm(l, sv.get("model", "anthropic/claude-3.5-haiku"),
                                              sv.get("use_vision", False),
                                              sv.get("vision_photos", 4))
            if verdict is True:
                status, reason = "ja", reason or "Meerblick bestaetigt"
            elif verdict is None:                       # Fehler -> unklar
                status = "moeglich"
            else:                                        # LLM verneint
                status = "moeglich" if kw else "nein"
                if kw:
                    reason = "Keyword-Treffer, LLM unsicher: " + reason
        else:
            status = "ja" if kw else "nein"
            reason = "Keyword-Treffer (LLM aus)" if kw else "kein Meerblick-Hinweis"

        l.seaview_status = status
        l.seaview = (status == "ja")
        l.seaview_reason = reason
        counts[status] += 1

        if require:
            if status == "ja":
                kept.append(l)
        else:
            kept.append(l)

    log.info("Meerblick: ja=%d, moeglich=%d, nein=%d (LLM%s, require=%s) -> %d behalten.",
             counts["ja"], counts["moeglich"], counts["nein"],
             " an" if use_llm else " aus", require, len(kept))
    return kept
