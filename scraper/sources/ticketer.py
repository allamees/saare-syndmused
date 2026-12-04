"""ticketer.ee — piletimüük (Saare KEK LIVE kontserdid, I Land Sound jm).

Avalehel on kõik müügil olevad sündmused:
  <div class="event" data-organizer="…"><a href="https://www.ticketer.ee/<slug>/">
    <h2>Pealkiri</h2>
    <div class="pretitle">L 26 DETSEMBER • SAARE KEK, KURESSAARE • 19:00</div>
Võtame ainult Saare maakonnas toimuvad. Täpse alguse, lõpu ja koha loeme
sündmuse lehe schema.org/Event andmetest (JSON-LD).
"""
from __future__ import annotations

import html
import json
import re

from ..common import Event, clean_text, get
from .piletilevi import SAARE_PLACES

NAME = "ticketer.ee"
LIST_URL = "https://www.ticketer.ee/"

CARD_RE = re.compile(
    r'<div class="event[^"]*"[^>]*>\s*<a href="([^"]+)".*?<h2>(.*?)</h2>\s*<div class="pretitle">(.*?)</div>', re.S
)
LD_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
SKIP = re.compile(r"kinkekaar", re.I)
FESTIVAL = re.compile(r"festival|sound\b", re.I)


def _text(s: str) -> str:
    return clean_text(html.unescape(re.sub(r"<[^>]+>", " ", s)))


def _names(title: str) -> str:
    """'SAARE KEK LIVE - … - VAIKO EPLIK' → '… - Vaiko Eplik'.

    Suurtähtedega pealkirjas on kriipsu järel tavaliselt esineja nimi (2–3 sõna).
    Kirjutame selle nimekujul, et hilisem väiketähtedeks muutmine nime ei rikuks.
    """
    letters = [c for c in title if c.isalpha()]
    if not letters or sum(c.isupper() for c in letters) / len(letters) < 0.7:
        return title
    parts = re.split(r"(\s*-\s*)", title)
    for i in range(2, len(parts), 2):
        words = parts[i].split()
        if 2 <= len(words) <= 3 and all(w.isalpha() and w.isupper() for w in words):
            parts[i] = " ".join(w.capitalize() for w in words)
    return "".join(parts)


def _event_ld(url: str) -> dict | None:
    page = get(url, delay=1.0).text
    for block in LD_RE.findall(page):
        try:
            j = json.loads(block, strict=False)   # kirjelduses võib olla reavahetusi
        except ValueError:
            continue
        for item in j if isinstance(j, list) else [j]:
            if isinstance(item, dict) and item.get("@type") == "Event" and item.get("startDate"):
                return item
    return None


def _place(ld: dict, venue: str) -> str:
    loc = ld.get("location") or {}
    if isinstance(loc, list):
        loc = loc[0] if loc else {}
    name = loc.get("name") or ""
    city = ((loc.get("address") or {}).get("addressLocality")) or ""
    if name and city and city.lower() not in name.lower():
        return f"{name}, {city}"
    return name or venue.title()


def fetch() -> list[Event]:
    out: list[Event] = []
    for url, title_html, pre in CARD_RE.findall(get(LIST_URL).text):
        title = _text(title_html)
        parts = [p.strip() for p in _text(pre).split("•")]
        venue = " ".join(parts[1:-1] if len(parts) > 2 else parts[1:])
        if not SAARE_PLACES.search(venue) or SKIP.search(title):
            continue
        ld = _event_ld(url)
        if not ld:
            continue
        start = ld["startDate"][:16]
        end = (ld.get("endDate") or "")[:16] or None
        all_day = False
        # mitmepäevane ilma kindla kellaajata (festival) → kogu päev
        if end and end[:10] != start[:10] and start[11:] == "00:00":
            start, end, all_day = start[:10], end[:10], True
        out.append(Event(
            title=_names(title),
            start=start,
            end=end,
            all_day=all_day,
            url=url,
            source=NAME,
            location=_place(ld, venue),
            image=(ld.get("image") or [""])[0] if isinstance(ld.get("image"), list) else (ld.get("image") or ""),
            description=clean_text(ld.get("description"), 400),
            raw_categories=["Festival"] if FESTIVAL.search(title) else ["Muusika"],
        ))
    return out
