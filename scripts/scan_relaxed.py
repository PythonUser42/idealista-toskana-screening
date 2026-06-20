"""Einmal-Analyse: erweiterten Satz (Flughafen <= AIR_MAX Min) per Vision auf
Meerblick scannen und ein eigenes Dashboard schreiben.

Aufruf:  USE_CACHED_RAW=1 AIR_MAX=40 PYTHONPATH=. python -u scripts/scan_relaxed.py
"""
import os
from concurrent.futures import ThreadPoolExecutor

import openrouteservice

from src.config import load_config
from src import fetch_idealista, filter as hardfilter, seaview, dashboard

AIR_MAX = float(os.environ.get("AIR_MAX", "40"))
GOLF_MAX = float(os.environ.get("GOLF_MAX", "30"))

cfg = load_config()
houses = hardfilter.apply(fetch_idealista.fetch(cfg), cfg)

# Fahrzeiten fuer alle Haeuser in einem Matrix-Call
tv = cfg["travel"]; air = tv["airport"]["lonlat"]; golfs = [g["lonlat"] for g in tv["golf_clubs"]]
client = openrouteservice.Client(key=os.environ["ORS_API_KEY"])
locs = [[h.lon, h.lat] for h in houses] + [air] + golfs
m = client.distance_matrix(locations=locs, sources=list(range(len(houses))),
                           destinations=list(range(len(houses), len(locs))),
                           profile="driving-car", metrics=["duration"])
for i, h in enumerate(houses):
    r = m["durations"][i]
    h.minutes_airport = round(r[0] / 60, 1)
    gt = min((r[j + 1], tv["golf_clubs"][j]["name"]) for j in range(len(golfs)))
    h.minutes_golf, h.golf_name = round(gt[0] / 60, 1), gt[1]

cand = [h for h in houses if h.minutes_airport <= AIR_MAX and h.minutes_golf <= GOLF_MAX]
print(f"Vision-Scan ueber {len(cand)} Haeuser (Flughafen<={AIR_MAX} & Golf<={GOLF_MAX}) ...", flush=True)
mdl = cfg["seaview"]["model"]

done = [0]
def judge(h):
    v, reason = seaview._judge_with_llm(h, mdl, True, 3)
    h.seaview_status = "ja" if v is True else ("moeglich" if v is None else "nein")
    h.seaview = (h.seaview_status == "ja")
    h.seaview_reason = reason
    done[0] += 1
    if h.seaview_status == "ja":
        print(f"  🌊 {h.price:>9.0f} EUR  fly{h.minutes_airport} golf{h.minutes_golf} | "
              f"{(h.location or '')[:30]} | {reason}", flush=True)
    return h

with ThreadPoolExecutor(max_workers=8) as ex:
    list(ex.map(judge, cand))

ja = [h for h in cand if h.seaview_status == "ja"]
mb = [h for h in cand if h.seaview_status == "moeglich"]
print(f"\n=== {len(ja)} bestaetigt, {len(mb)} moeglich (von {len(cand)}) ===", flush=True)

# Dashboard fuer den erweiterten Satz schreiben (sea-view zuerst)
out = dashboard.write(cand, cfg, new_ids=set(), changed_ids=set(),
                      updated=f"erweitert: Flughafen<={AIR_MAX}min")
print("Dashboard:", out, flush=True)
