"""Schritt 1: Idealista-Listings ueber einen Apify-Actor holen.

Idealista blockt Eigen-Scraping (DataDome + Geo-Sperre). Deshalb laeuft die
Beschaffung ueber einen fertigen Apify-Actor mit Residential-Proxies.

CLI-Trockenlauf:  python -m src.fetch_idealista
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import List

from apify_client import ApifyClient

from .models import Listing

log = logging.getLogger(__name__)


def _build_actor_input(cfg: dict) -> dict:
    """Input fuer memo23/idealista-scraper (pay-per-event).

    Schema: startUrls (array von {url}), maxItems, proxy (object),
    splitByPrice (umgeht Idealistas 1500-Limit), enrichEmails (Kontakt-Mails).
    """
    ap = cfg["apify"]
    return {
        "startUrls": [{"url": u} for u in ap.get("start_urls", [])],
        "maxItems": ap.get("max_items", 200),
        "splitByPrice": ap.get("split_by_price", True),
        "enrichEmails": ap.get("enrich_emails", False),
        "proxy": {"useApifyProxy": True,
                  "apifyProxyGroups": [ap.get("proxy_group", "RESIDENTIAL")]},
    }


def fetch(cfg: dict, save_raw: bool = True) -> List[Listing]:
    # Dev-Modus: zwischengespeicherte Rohdaten nutzen statt (kostenpflichtig)
    # neu zu scrapen.  USE_CACHED_RAW=1 python -m src.main
    cache = Path(cfg["output"]["data_dir"]) / "raw_idealista.json"
    if os.environ.get("USE_CACHED_RAW") and cache.exists():
        raw_items = json.loads(cache.read_text(encoding="utf-8"))
        log.info("CACHE: %d Roh-Eintraege aus %s geladen (kein Apify-Lauf).", len(raw_items), cache)
        uniq = {l.id: l for l in (Listing.from_raw(r) for r in raw_items if isinstance(r, dict))}
        return list(uniq.values())

    token = os.environ.get("APIFY_TOKEN")
    if not token:
        raise RuntimeError("APIFY_TOKEN fehlt (.env).")

    client = ApifyClient(token)
    actor_id = cfg["apify"]["actor_id"]
    actor_input = _build_actor_input(cfg)

    log.info("Starte Apify-Actor %s (max %s Items) ...", actor_id, cfg["apify"].get("max_items"))
    run = client.actor(actor_id).call(run_input=actor_input)
    dataset_id = run["defaultDatasetId"]

    raw_items = list(client.dataset(dataset_id).iterate_items())
    log.info("Apify lieferte %d Roh-Eintraege.", len(raw_items))

    if save_raw:
        out = Path(cfg["output"]["data_dir"]) / "raw_idealista.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(raw_items, ensure_ascii=False, indent=2), encoding="utf-8")

    listings = [Listing.from_raw(r) for r in raw_items if isinstance(r, dict)]
    # Duplikate ueber die Listing-ID entfernen.
    uniq = {l.id: l for l in listings}
    return list(uniq.values())


if __name__ == "__main__":
    import logging as _l

    from .config import load_config

    _l.basicConfig(level=_l.INFO, format="%(levelname)s %(message)s")
    _cfg = load_config()
    _items = fetch(_cfg)
    print(f"\n{len(_items)} Listings geholt. Beispiel:")
    if _items:
        s = _items[0]
        print(f"  {s.title} | {s.price} € | {s.property_type} | ({s.lat},{s.lon}) | {s.contact_phone}")
