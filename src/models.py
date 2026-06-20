"""Listing-Datenmodell + tolerante Normalisierung des Apify-Outputs.

Verschiedene Apify-Idealista-Actors liefern leicht unterschiedliche
Feldnamen. `Listing.from_raw` versucht deshalb mehrere uebliche Schluessel
und ist absichtlich defensiv (fehlende Felder -> None statt Crash).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, asdict
from typing import Any, Optional


def _first(d: dict, *keys, default=None):
    """Erster nicht-leerer Wert unter mehreren moeglichen Schluesseln."""
    for k in keys:
        if k in d and d[k] not in (None, "", [], {}):
            return d[k]
    return default


def _to_float(v) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    # Strings wie "1.250.000 €" oder "1,250,000" robust parsen.
    s = str(v)
    s = s.replace("€", "").replace("EUR", "").strip()
    s = s.replace(".", "").replace(",", ".") if s.count(",") <= 1 else s.replace(",", "")
    digits = "".join(ch for ch in s if ch.isdigit() or ch == ".")
    try:
        return float(digits) if digits else None
    except ValueError:
        return None


def _dig(d: dict, *path):
    """Verschachtelt nachschlagen, z.B. _dig(raw, 'contactInfo', 'phone')."""
    cur: Any = d
    for p in path:
        if isinstance(cur, dict) and p in cur:
            cur = cur[p]
        elif isinstance(cur, list) and isinstance(p, int) and -len(cur) <= p < len(cur):
            cur = cur[p]
        else:
            return None
    return cur or None


@dataclass
class Listing:
    id: str
    url: Optional[str] = None
    title: Optional[str] = None
    price: Optional[float] = None
    property_type: Optional[str] = None
    size_m2: Optional[float] = None
    rooms: Optional[Any] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    location: Optional[str] = None
    description: Optional[str] = None
    photos: list = field(default_factory=list)
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_agency: Optional[str] = None

    # von der Pipeline befuellt
    minutes_airport: Optional[float] = None
    minutes_golf: Optional[float] = None
    golf_name: Optional[str] = None
    seaview: Optional[bool] = None          # True nur bei bestaetigtem Meerblick
    seaview_status: Optional[str] = None    # "ja" | "moeglich" | "nein"
    seaview_reason: Optional[str] = None

    @classmethod
    def from_raw(cls, raw: dict) -> "Listing":
        # Koordinaten: memo23 -> ubication; sonst diverse Flach-Varianten.
        lat = _to_float(_dig(raw, "ubication", "latitude")
                        or _first(raw, "latitude", "lat")
                        or _dig(raw, "coordinates", "latitude") or _dig(raw, "location", "latitude"))
        lon = _to_float(_dig(raw, "ubication", "longitude")
                        or _first(raw, "longitude", "lng", "lon")
                        or _dig(raw, "coordinates", "longitude") or _dig(raw, "location", "longitude"))

        # Fotos: memo23 -> multimedia.images[].url; sonst images/photos.
        photos = _dig(raw, "multimedia", "images") or _first(raw, "images", "photos", "pictures", default=[]) or []
        if photos and isinstance(photos[0], dict):
            photos = [p.get("url") or p.get("src") for p in photos if isinstance(p, dict)]
        photos = [p for p in photos if p][:6]

        lid = str(_first(raw, "adid", "id", "propertyCode", "adId", "code")
                  or _dig(raw, "basicInfo", "propertyCode")
                  or _first(raw, "detailWebLink", "url", "link", default="unknown"))

        # Objekttyp: aussagekraeftige Idealista-Taxonomie (chalet/countryHouse/flat...).
        ptype = (_first(raw, "extendedPropertyType", "homeType")
                 or _dig(raw, "detailedType", "typology")
                 or _first(raw, "propertyType", "type", "typology", default="") or "").strip()

        title = _dig(raw, "suggestedTexts", "title") or _first(raw, "title", "name")

        desc = (_first(raw, "propertyComment", "description", "comment", "longDescription")
                or _dig(raw, "comments", 0, "propertyComment") or "")

        return cls(
            id=lid,
            url=_first(raw, "detailWebLink", "url", "permalink"),
            title=title,
            price=_to_float(_first(raw, "price", "priceAmount") or _dig(raw, "priceInfo", "amount")
                            or _dig(raw, "price", "amount")),
            property_type=ptype,
            size_m2=_to_float(_dig(raw, "moreCharacteristics", "constructedArea")
                              or _first(raw, "size", "constructedArea", "surface", "sizeM2", "area")),
            rooms=_dig(raw, "moreCharacteristics", "roomNumber") or _first(raw, "rooms", "bedrooms", "roomNumber"),
            lat=lat, lon=lon,
            location=_dig(raw, "ubication", "title")
                     or _first(raw, "address", "location", "municipality", "neighborhood", "district"),
            description=desc,
            photos=photos,
            contact_name=_dig(raw, "contactInfo", "contactName")
                         or _first(raw, "contactName", "advertiserName") or _dig(raw, "contact", "name"),
            contact_phone=_dig(raw, "contactInfo", "phone1", "phoneNumberForMobileDialing")
                          or _dig(raw, "contactInfo", "phone1", "formattedPhoneWithPrefix")
                          or _first(raw, "phone", "contactPhone") or _dig(raw, "contact", "phone"),
            contact_agency=_dig(raw, "contactInfo", "commercialName")
                           or _first(raw, "agencyName", "agency", "professionalName")
                           or _dig(raw, "contact", "agency"),
        )

    def content_hash(self) -> str:
        """Hash ueber preisrelevante Felder -> erkennt Aenderungen."""
        basis = f"{self.price}|{self.property_type}|{self.title}"
        return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:16]

    def as_dict(self) -> dict:
        return asdict(self)
