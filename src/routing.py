"""Schritt 3: Auto-Fahrzeiten via OpenRouteService-Matrix.

Ein einziger Matrix-Call pro Lauf: alle Kandidaten als Quellen, die fixen
POIs (Flughafen Pisa + Golfclubs) als Ziele. Behalten wird, wer Flughafen
UND naechsten Golfclub jeweils <= Schwelle erreicht.

Hinweis: ORS-Koordinaten sind [lon, lat].
"""
from __future__ import annotations

import logging
import os
from typing import List

import openrouteservice

from .models import Listing

log = logging.getLogger(__name__)


def apply(listings: List[Listing], cfg: dict) -> List[Listing]:
    if not listings:
        return []

    api_key = os.environ.get("ORS_API_KEY")
    if not api_key:
        raise RuntimeError("ORS_API_KEY fehlt (.env). Kostenlos: account.heigit.org")

    tv = cfg["travel"]
    airport = tv["airport"]
    golfs = tv["golf_clubs"]
    max_air = tv["max_minutes_airport"]
    max_golf = tv["max_minutes_golf"]

    # Quellen = Kandidaten, Ziele = Flughafen + alle Golfclubs.
    sources = [[l.lon, l.lat] for l in listings]
    poi_coords = [airport["lonlat"]] + [g["lonlat"] for g in golfs]
    locations = sources + poi_coords

    src_idx = list(range(len(sources)))
    dst_idx = list(range(len(sources), len(locations)))

    client = openrouteservice.Client(key=api_key)
    matrix = client.distance_matrix(
        locations=locations,
        sources=src_idx,
        destinations=dst_idx,
        profile="driving-car",
        metrics=["duration"],
        units="m",
    )
    durations = matrix["durations"]  # [n_sources][n_dests], Sekunden

    kept: List[Listing] = []
    for i, l in enumerate(listings):
        row = durations[i]
        if row is None or row[0] is None:
            continue
        air_min = row[0] / 60.0
        # Index 1..N sind die Golfclubs.
        golf_times = [(durations[i][j + 1], golfs[j]["name"]) for j in range(len(golfs))
                      if durations[i][j + 1] is not None]
        if not golf_times:
            continue
        golf_sec, golf_name = min(golf_times, key=lambda t: t[0])
        golf_min = golf_sec / 60.0

        l.minutes_airport = round(air_min, 1)
        l.minutes_golf = round(golf_min, 1)
        l.golf_name = golf_name

        if air_min <= max_air and golf_min <= max_golf:
            kept.append(l)

    log.info("Fahrzeit-Filter: %d -> %d (Flughafen<=%smin & Golf<=%smin).",
             len(listings), len(kept), max_air, max_golf)
    return kept
