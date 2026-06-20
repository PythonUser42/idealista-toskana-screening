# Toskana Immobilien-Screening (Idealista)

Screent täglich automatisiert **Idealista** nach **Häusern zum Kauf** im Raum
**Lucca/Pisa** und schreibt die Treffer **inkl. Kontaktdaten** in ein
interaktives **HTML-Dashboard** (`data/dashboard.html`). Kriterien (anpassbar in
`config.yaml`):

- Haus/Villa (keine Wohnungen), **Meerblick**
- Budget **≤ 1.500.000 €**
- **Flughafen Pisa ≤ 30 Min** mit dem Auto
- **Golfclub ≤ 30 Min** mit dem Auto

## Architektur

```
fetch_idealista (Apify) → filter (Typ/Preis) → routing (ORS-Fahrzeiten)
→ seaview (Keyword + LLM) → state (Dedup/Diff) → dashboard (HTML + CSV)
```

Idealista blockt Eigen-Scraping (DataDome). Daten kommen deshalb über einen
**Apify-Actor** mit Residential-Proxies. Fahrzeiten via **OpenRouteService**
(ein Matrix-Call/Lauf). Meerblick: günstiger Keyword-Vorfilter + LLM-Check
(via **OpenRouter**). Ergebnis: ein self-contained Dashboard, das jeder Lauf neu
schreibt (NEU-/Preis-Badges, Filter nach Preis/Fahrzeit, Sortierung).

## Setup

```bash
cd BeispielPlattform
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # falls noch nicht vorhanden; Werte eintragen
```

### Benötigte Keys (in `.env`)

| Variable | Woher | Pflicht |
|---|---|---|
| `APIFY_TOKEN` | apify.com → Settings → Integrations | ✅ (gesetzt) |
| `ORS_API_KEY` | account.heigit.org (kostenlos) | ✅ (gesetzt) |
| `OPENROUTER_API_KEY` | openrouter.ai/keys | optional* (gesetzt) |
| `CAPSOLVER_KEY` | capsolver.com | optional (mehr Treffer) |

\* Ohne OpenRouter-Key fällt die Meerblick-Erkennung auf reine Keywords zurück.

### Such-URL setzen

Die Platzhalter-URLs in `config.yaml → apify.start_urls` vor dem ersten
Echtlauf ersetzen:

1. Auf **idealista.it** Filter setzen (Region Lucca/Pisa, *case indipendenti/ville*,
   Verkauf, Preis bis 1,5 Mio).
2. URL aus der Adressleiste kopieren und unter `start_urls` einsetzen.

(Die Geo-Kriterien Flughafen/Golf werden ohnehin nachgelagert exakt berechnet —
die Such-URL muss nur grob die Region/Objektart/Preis eingrenzen.)

## Nutzung

```bash
# Einzelne Stufe testen (holt echte Daten von Apify):
python -m src.fetch_idealista

# Kompletter Lauf:
python -m src.main          # oder: bash run.sh

# Dashboard öffnen:
bash serve.sh               # öffnet data/dashboard.html im Browser
```

Ergebnisse: **`data/dashboard.html`** (interaktiv: NEU-/Preis-Badges, Filter nach
Preis/Fahrzeit, Sortierung, Kontakt + Telefon-Link) und `data/matches.csv`.
Log: `data/run.log`.

## Täglich automatisch (launchd, macOS)

```bash
cp com.user.idealista.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.user.idealista.plist   # läuft tgl. 08:00
launchctl list | grep idealista                                  # prüfen
```

Stoppen: `launchctl unload ~/Library/LaunchAgents/com.user.idealista.plist`.

## Kriterien ändern

Alles in `config.yaml`: Budget, Objekttypen, Fahrzeit-Schwellen, Golfclub-Liste
(weitere Plätze als `name` + `lonlat` ergänzen), Meerblick-Keywords, Such-URLs.

## Hinweis

Privater Gebrauch. Kontaktdaten ausschließlich für eigene Kaufanfragen nutzen
(DSGVO). Apify-Scraping bewegt sich in Idealistas ToS-Graubereich; für
kommerziellen Einsatz die offizielle Idealista-API beantragen.
