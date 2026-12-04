"""piletimaailm.com — Saare maakonnas toimuvad etendused ja kontserdid.

Otsime toimumiskoha nime järgi (Kuressaare, Saare(maa), Orissaare, Muhu) ja
võtame iga lavastuse/kontserdi lehelt need toimumisajad, mille koht on Saare
maakonnas (paljud lavastused tuuritavad üle Eesti).
Etenduse real on koht pärast nuppu „Osta pilet“:
  N 17.12.2026 19:00 Koit Toome … Osta pilet "Jõulukontserdid", Kuressaare kirik Vabu kohti: 120 , Tavahinnad: 40-49 € …
Leht on Cloudflare'i taga, seega teeme vähe päringuid ja aeglaselt.
"""
from __future__ import annotations

import re
from urllib.parse import urlencode

from bs4 import BeautifulSoup

from ..common import Event, clean_text, get
from .piletilevi import SAARE_PLACES

NAME = "piletimaailm.com"
SEARCH_BASE = "https://www.piletimaailm.com/performances/search?"
VENUE_QUERIES = ["Kuressaare", "Saare", "Orissaare", "Muhu"]
SEARCH = SEARCH_BASE + urlencode({"venue[name]": "Kuressaare", "commit": "Otsi"})   # avalik link jaluses

DATE_RE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})\s+(\d{1,2}):(\d{2})")
VENUE_RE = re.compile(r"(?:Osta pilet|Välja müüdud!?)\s+(.*?)\s*(?:Vabu kohti|Tavahinnad|$)", re.I)
PRICE_RE = re.compile(r"Tavahinnad:\s*([\d.,\s-]+€)")
MUSIC = re.compile(r"kontser|tuur\b|tänutuur|laul|orkester|koor\b|jazz|ansambel", re.I)
# Koha nimes terve sõnana (muidu „Muraste“ ⊃ „aste“); teise linna saal (Salme Kultuurikeskus, Tallinn) välja
SAARE_WORD = re.compile(r"\b(?:" + SAARE_PLACES.pattern + r")\b", re.I)
OTHER_TOWN = re.compile(r"\b(tallinn|tartu|pärnu|narva|viljandi|rakvere|haapsalu|keila|saue)\b", re.I)
REGION = re.compile(r"^(saaremaa|saare maakond|muhu|eesti)$", re.I)


def _search(venue: str) -> list[tuple[str, str]]:
    url = SEARCH_BASE + urlencode({"name": "", "performance[full_name_et]": "", "venue[name]": venue,
                                   "from": "", "to": "", "commit": "Otsi"})
    soup = BeautifulSoup(get(url, delay=1.5).text, "lxml")
    out = []
    for div in soup.select("div.event"):
        a = div.select_one(".event-title a")
        if a and a.get("href"):
            out.append((clean_text(a.get_text()), a["href"]))
    return out


def _venue(raw: str) -> str:
    """Rea lõpus on koht, ees võib olla autor või alapealkiri:
    '"Jõulukontserdid", Kuressaare kirik' → 'Kuressaare kirik'
    'Aarne Mägi, Kuressaare Teater'      → 'Kuressaare Teater'
    'Salme Rahvamaja, Saaremaa'          → 'Salme Rahvamaja, Saaremaa'
    """
    raw = re.sub(r"\s+(Pilet nõutav|NB\b|Kestus|Vanusepiirang|Etendus kestab).*$", "", raw, flags=re.I)
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if not parts:
        return ""
    if len(parts) >= 2 and REGION.match(parts[-1]):
        return ", ".join(parts[-2:])
    # koha nime järel võib tulla lisalause („Kuressaare Teater Perekonnalugu …“)
    m = re.match(r"(.*?\b(?:teater|kultuurikeskus|kultuurimaja|rahvamaja|kirik|kool|saal|keskus|loss|linnus))\b",
                 parts[-1], re.I)
    return m.group(1) if m else parts[-1]


def _title(t: str) -> str:
    return (t[0] + t[1:].lower()) if t.isupper() else t


def fetch() -> list[Event]:
    shows: dict[str, str] = {}
    for q in VENUE_QUERIES:
        for title, href in _search(q):
            shows.setdefault(re.sub(r"\?.*$", "", href), title)

    out: list[Event] = []
    seen: set[tuple[str, str]] = set()
    for href, title in shows.items():
        try:
            page = BeautifulSoup(get(href + "?lang=et_EE", delay=2.0).text, "lxml")
        except Exception as e:  # üks lavastus ei tohi kogu allikat katki teha
            print(f"    ! {href}: {e}")
            continue
        desc_el = page.select_one(".event-description, .description, #event_description")
        desc = clean_text(desc_el.get_text("\n"), 400) if desc_el else ""
        img_el = page.select_one("meta[property='og:image']")
        img = img_el["content"] if img_el else ""
        for row in page.select("#event_performances .event"):
            text = re.sub(r"\s+", " ", row.get_text(" ")).strip()
            m = DATE_RE.search(text)
            vm = VENUE_RE.search(text)
            if not m or not vm:
                continue
            venue = _venue(vm.group(1))
            # „…, Tallinn, Salme Kultuurikeskus“: linna nimi eraldi komaosana → mujal
            if not SAARE_WORD.search(venue) or any(OTHER_TOWN.fullmatch(p.strip()) for p in vm.group(1).split(",")):
                continue
            d, mo, y, hh, mm = m.groups()
            start = f"{y}-{mo}-{d}T{int(hh):02d}:{mm}"
            if (href, start) in seen:
                continue
            seen.add((href, start))
            pm = PRICE_RE.search(text)
            out.append(Event(
                title=_title(title),
                start=start,
                url=href + "?lang=et_EE",
                source=NAME,
                location=venue,
                price=clean_text(pm.group(1)) if pm else "",
                image=img,
                description=desc,
                raw_categories=["Muusika"] if MUSIC.search(title + " " + vm.group(1)) else ["Teater"],
            ))
    return out
