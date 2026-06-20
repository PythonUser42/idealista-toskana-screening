"""Schritt 2: harte, deterministische Filter (Typ, Preis, Koordinaten)."""
from __future__ import annotations

import logging
from typing import List

from .models import Listing

log = logging.getLogger(__name__)


def _type_ok(listing: Listing, allowed: List[str], excluded: List[str]) -> bool:
    text = f"{listing.property_type or ''} {listing.title or ''}".lower()
    if any(x in text for x in excluded):
        return False
    # Wenn allowed-Liste gesetzt ist, muss mind. ein Begriff matchen.
    return any(a in text for a in allowed) if allowed else True


def apply(listings: List[Listing], cfg: dict) -> List[Listing]:
    crit = cfg["criteria"]
    max_price = crit["max_price"]
    allowed = [a.lower() for a in crit.get("allowed_types", [])]
    excluded = [e.lower() for e in crit.get("excluded_types", [])]

    kept: List[Listing] = []
    for l in listings:
        if l.price is None or l.price > max_price:
            continue
        if l.lat is None or l.lon is None:
            continue
        if not _type_ok(l, allowed, excluded):
            continue
        kept.append(l)

    log.info("Harte Filter: %d -> %d Objekte (Preis<=%s, Typ=Haus, Koordinaten).",
             len(listings), len(kept), max_price)
    return kept
