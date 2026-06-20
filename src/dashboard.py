"""Schritt 6: interaktives HTML-Dashboard + CSV-Export.

Schreibt bei jedem Lauf `data/dashboard.html` (self-contained, kein Server
noetig) und `data/matches.csv`. Die Listings werden als JSON in die Seite
eingebettet; Filtern/Sortieren passiert client-seitig in Vanilla-JS.
"""
from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import List

from jinja2 import Template

from .models import Listing

log = logging.getLogger(__name__)

CSV_FIELDS = ["title", "price", "property_type", "size_m2", "location",
              "minutes_airport", "minutes_golf", "golf_name", "seaview_status",
              "seaview_reason", "contact_name", "contact_phone", "contact_agency", "url"]

_PAGE = Template(r"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Toskana Immobilien-Screen</title>
<style>
  :root { --bg:#0f1115; --card:#181b22; --line:#262a33; --txt:#e8eaed; --mut:#9aa3af;
          --accent:#4f9dff; --good:#34d399; --new:#f59e0b; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--txt);
         font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif; }
  header { padding:20px 24px; border-bottom:1px solid var(--line); position:sticky; top:0;
           background:rgba(15,17,21,.92); backdrop-filter:blur(8px); z-index:5; }
  h1 { margin:0 0 4px; font-size:20px; }
  .sub { color:var(--mut); font-size:13px; }
  .stats { display:flex; gap:18px; margin-top:12px; flex-wrap:wrap; }
  .stat { background:var(--card); border:1px solid var(--line); border-radius:10px;
          padding:8px 14px; font-size:13px; }
  .stat b { font-size:18px; display:block; }
  .controls { display:flex; gap:12px; flex-wrap:wrap; align-items:flex-end; margin-top:14px; }
  .controls label { font-size:12px; color:var(--mut); display:flex; flex-direction:column; gap:4px; }
  .controls input, .controls select { background:var(--card); color:var(--txt);
          border:1px solid var(--line); border-radius:8px; padding:7px 9px; font-size:13px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(330px,1fr));
          gap:16px; padding:20px 24px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:14px;
          overflow:hidden; display:flex; flex-direction:column; }
  .card img { width:100%; height:190px; object-fit:cover; background:#23262e; }
  .card .body { padding:13px 14px; display:flex; flex-direction:column; gap:7px; }
  .price { font-size:20px; font-weight:700; }
  .title a { color:var(--accent); text-decoration:none; font-weight:600; font-size:14px; }
  .meta { color:var(--mut); font-size:12.5px; }
  .badges { display:flex; gap:6px; flex-wrap:wrap; }
  .badge { font-size:11px; padding:2px 8px; border-radius:999px; font-weight:600; }
  .b-new { background:rgba(245,158,11,.18); color:var(--new); }
  .b-chg { background:rgba(79,157,255,.18); color:var(--accent); }
  .b-sea { background:rgba(52,211,153,.16); color:var(--good); }
  .b-maybe { background:rgba(148,163,184,.18); color:#cbd5e1; }
  .times { display:flex; gap:14px; font-size:13px; }
  .contact { background:#11141a; border:1px solid var(--line); border-radius:8px;
             padding:8px 10px; font-size:12.5px; margin-top:2px; }
  .contact b { color:var(--txt); }
  .empty { color:var(--mut); padding:40px 24px; }
  a.phone { color:var(--good); text-decoration:none; }
</style></head>
<body>
<header>
  <h1>🏡 Toskana Immobilien-Screen</h1>
  <div class="sub">Idealista · Raum Pisa/Lucca · Stand: {{ updated }}</div>
  <div class="stats">
    <div class="stat"><b id="s-total">0</b>Treffer sichtbar</div>
    <div class="stat"><b style="color:var(--new)">{{ n_new }}</b>neu</div>
    <div class="stat"><b style="color:var(--accent)">{{ n_changed }}</b>geändert</div>
    <div class="stat"><b>{{ budget }} €</b>Budget · ✈️⛳ ≤30 Min</div>
  </div>
  <div class="controls">
    <label>Suche<input id="q" placeholder="Ort, Titel…" oninput="render()"></label>
    <label>Max. Preis €<input id="maxp" type="number" step="50000" oninput="render()"></label>
    <label>Max. ✈️ Min<input id="maxa" type="number" oninput="render()"></label>
    <label>Max. ⛳ Min<input id="maxg" type="number" oninput="render()"></label>
    <label>Sortieren<select id="sort" onchange="render()">
      <option value="sea">Meerblick zuerst</option>
      <option value="new">Neu zuerst</option>
      <option value="price_asc">Preis ↑</option>
      <option value="price_desc">Preis ↓</option>
      <option value="airport">✈️ Fahrzeit</option>
      <option value="golf">⛳ Fahrzeit</option>
    </select></label>
    <label>Meerblick<select id="sea" onchange="render()">
      <option value="all">alle</option>
      <option value="jam">ja + möglich</option>
      <option value="ja">nur bestätigt</option>
    </select></label>
    <label><input type="checkbox" id="onlynew" onchange="render()"> nur neue/geänderte</label>
  </div>
</header>
<div id="grid" class="grid"></div>
<script>
const DATA = {{ data_json }};
const eur = n => n==null ? "–" : n.toLocaleString("de-DE") + " €";
const g = id => document.getElementById(id);

function render() {
  const q = g("q").value.toLowerCase().trim();
  const maxp = parseFloat(g("maxp").value) || Infinity;
  const maxa = parseFloat(g("maxa").value) || Infinity;
  const maxg = parseFloat(g("maxg").value) || Infinity;
  const onlynew = g("onlynew").checked;
  const sort = g("sort").value;
  const sea = g("sea").value;
  const seaRank = {ja:2, moeglich:1, nein:0};

  let rows = DATA.filter(d => {
    if (onlynew && !d.is_new && !d.is_changed) return false;
    if (sea==="ja"  && d.seaview_status!=="ja") return false;
    if (sea==="jam" && d.seaview_status==="nein") return false;
    if (d.price != null && d.price > maxp) return false;
    if (d.minutes_airport != null && d.minutes_airport > maxa) return false;
    if (d.minutes_golf != null && d.minutes_golf > maxg) return false;
    if (q) {
      const hay = ((d.title||"")+" "+(d.location||"")+" "+(d.contact_agency||"")).toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  rows.sort((a,b) => {
    if (sort==="price_asc")  return (a.price||1e15)-(b.price||1e15);
    if (sort==="price_desc") return (b.price||0)-(a.price||0);
    if (sort==="airport")    return (a.minutes_airport||1e9)-(b.minutes_airport||1e9);
    if (sort==="golf")       return (a.minutes_golf||1e9)-(b.minutes_golf||1e9);
    if (sort==="new")        return (b.is_new+b.is_changed)-(a.is_new+a.is_changed);
    return (seaRank[b.seaview_status]||0)-(seaRank[a.seaview_status]||0); // sea
  });

  g("s-total").textContent = rows.length;
  const grid = g("grid");
  if (!rows.length) { grid.innerHTML = '<div class="empty">Keine Treffer für diese Filter.</div>'; return; }

  grid.innerHTML = rows.map(d => `
    <div class="card">
      ${d.photo ? `<img src="${d.photo}" loading="lazy" onerror="this.style.display='none'">` : ""}
      <div class="body">
        <div class="badges">
          ${d.is_new ? '<span class="badge b-new">NEU</span>' : ""}
          ${d.is_changed ? '<span class="badge b-chg">PREIS/UPDATE</span>' : ""}
          ${d.seaview_status==="ja" ? '<span class="badge b-sea">🌊 Meerblick</span>'
            : d.seaview_status==="moeglich" ? '<span class="badge b-maybe">🌊 möglich</span>' : ""}
        </div>
        <div class="price">${eur(d.price)}</div>
        <div class="title"><a href="${d.url||'#'}" target="_blank">${d.title||"Objekt"}</a></div>
        <div class="meta">${[d.property_type, d.size_m2?Math.round(d.size_m2)+" m²":null, d.location].filter(Boolean).join(" · ")}</div>
        <div class="times">
          <span>✈️ Pisa <b>${d.minutes_airport??"–"}</b> Min</span>
          <span>⛳ ${d.golf_name||"Golf"} <b>${d.minutes_golf??"–"}</b> Min</span>
        </div>
        ${d.seaview_reason ? `<div class="meta">🌊 ${d.seaview_reason}</div>`:""}
        <div class="contact">
          <b>Kontakt:</b> ${d.contact_name||"–"}${d.contact_agency?` (${d.contact_agency})`:""}
          ${d.contact_phone?` · <a class="phone" href="tel:${d.contact_phone}">📞 ${d.contact_phone}</a>`:""}
        </div>
      </div>
    </div>`).join("");
}
render();
</script>
</body></html>
""")


def _to_view(listing: Listing, new_ids: set, changed_ids: set) -> dict:
    d = listing.as_dict()
    d["photo"] = listing.photos[0] if listing.photos else None
    d["is_new"] = listing.id in new_ids
    d["is_changed"] = listing.id in changed_ids
    d.pop("photos", None)
    return d


def write(listings: List[Listing], cfg: dict, new_ids: set, changed_ids: set,
          updated: str) -> Path:
    data_dir = Path(cfg["output"]["data_dir"])
    data_dir.mkdir(parents=True, exist_ok=True)

    # CSV (Gesamtbestand)
    with open(data_dir / "matches.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for l in listings:
            row = l.as_dict()
            w.writerow({k: row.get(k) for k in CSV_FIELDS})

    # HTML-Dashboard
    views = [_to_view(l, new_ids, changed_ids) for l in listings]
    html = _PAGE.render(
        data_json=json.dumps(views, ensure_ascii=False),
        updated=updated,
        n_new=len(new_ids),
        n_changed=len(changed_ids),
        budget="{:,.0f}".format(cfg["criteria"]["max_price"]).replace(",", "."),
    )
    out = data_dir / cfg["output"].get("dashboard_file", "dashboard.html")
    out.write_text(html, encoding="utf-8")
    log.info("Dashboard geschrieben: %s (%d Treffer, %d neu, %d geaendert).",
             out, len(listings), len(new_ids), len(changed_ids))
    return out
