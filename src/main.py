"""Orchestrierung der Screening-Pipeline.

Ablauf: fetch -> filter -> routing -> seaview -> diff/state -> e-mail -> export.
Jede Stufe ist gekapselt; ein Fehler wird geloggt, bricht aber nicht
zwingend den ganzen Lauf ab (ausser die Datenbeschaffung scheitert).

Aufruf:  python -m src.main
"""
from __future__ import annotations

import datetime as dt
import logging
import sys
from pathlib import Path

from . import dashboard, fetch_idealista, filter as hardfilter, routing, seaview, state
from .config import load_config


def _setup_logging(data_dir: str) -> None:
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(Path(data_dir) / "run.log", encoding="utf-8"),
        ],
    )


def run(now_iso: str | None = None) -> int:
    cfg = load_config()
    data_dir = cfg["output"]["data_dir"]
    _setup_logging(data_dir)
    log = logging.getLogger("main")

    # now_iso wird von aussen reingereicht (Tests/Reproduzierbarkeit).
    now_iso = now_iso or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    log.info("=== Screening-Lauf %s ===", now_iso)

    # 1. Daten holen (kritisch – ohne Daten kein Lauf)
    listings = fetch_idealista.fetch(cfg)

    # 2. harte Filter
    listings = hardfilter.apply(listings, cfg)

    # 3. Fahrzeiten
    if listings:
        listings = routing.apply(listings, cfg)

    # 4. Meerblick
    if listings:
        listings = seaview.apply(listings, cfg)

    log.info("Finale Treffer: %d", len(listings))

    # 5. Diff gegen State
    new_items, changed_items = state.diff_and_save(listings, cfg, now_iso)

    # 6. Dashboard (HTML) + CSV schreiben
    new_ids = {l.id for l in new_items}
    changed_ids = {l.id for l in changed_items}
    out = dashboard.write(listings, cfg, new_ids, changed_ids, updated=now_iso)

    log.info("=== Lauf fertig: %d Treffer, %d neu, %d geaendert -> %s ===",
             len(listings), len(new_items), len(changed_items), out)
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
