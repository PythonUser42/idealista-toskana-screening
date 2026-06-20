"""Schritt 5: Persistenz, Dedup/Diff und Master-Exporte.

SQLite merkt sich gesehene Listings (per ID + Inhalts-Hash). Beim Lauf
ergibt der Abgleich, welche Objekte NEU oder GEAENDERT (z.B. Preis) sind.
Zusaetzlich werden alle aktuellen Treffer nach CSV + HTML exportiert.
"""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import List, Tuple

from .models import Listing

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
    id          TEXT PRIMARY KEY,
    hash        TEXT,
    price       REAL,
    title       TEXT,
    url         TEXT,
    first_seen  TEXT,
    last_seen   TEXT
);
"""


def _conn(data_dir: str) -> sqlite3.Connection:
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(Path(data_dir) / "state.sqlite"))
    conn.execute(SCHEMA)
    return conn


def diff_and_save(listings: List[Listing], cfg: dict, now_iso: str) -> Tuple[List[Listing], List[Listing]]:
    """Gibt (neue, geaenderte) zurueck und aktualisiert die DB."""
    data_dir = cfg["output"]["data_dir"]
    conn = _conn(data_dir)
    cur = conn.cursor()

    new_items: List[Listing] = []
    changed_items: List[Listing] = []

    for l in listings:
        h = l.content_hash()
        row = cur.execute("SELECT hash FROM listings WHERE id = ?", (l.id,)).fetchone()
        if row is None:
            new_items.append(l)
            cur.execute(
                "INSERT INTO listings (id, hash, price, title, url, first_seen, last_seen)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (l.id, h, l.price, l.title, l.url, now_iso, now_iso),
            )
        else:
            if row[0] != h:
                changed_items.append(l)
            cur.execute("UPDATE listings SET hash=?, price=?, last_seen=? WHERE id=?",
                        (h, l.price, now_iso, l.id))

    conn.commit()
    conn.close()
    log.info("State: %d neu, %d geaendert (von %d Treffern).",
             len(new_items), len(changed_items), len(listings))
    return new_items, changed_items
