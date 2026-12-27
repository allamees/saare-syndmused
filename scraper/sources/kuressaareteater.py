"""Kuressaare Teatri mängukava (ka külalisetendused).

Lehel https://kuressaareteater.ee/mangukava/ on näha ainult jooksev kuu. Järgmised
kuud küsib leht taustal aadressilt wp-admin/admin-ajax.php — sama teeb see skript.
"""
from __future__ import annotations

import json
import re
from datetime import date

from ..common import ET_MONTHS, Event, clean_text, get, infer_year, today
from .piletilevi import SAARE_PLACES

NAME = "Kuressaare Teater"
NAME_NEXT = "Kuressaare Teater (järgmised kuud)"
LIST_URL = "https://kuressaareteater.ee/mangukava/"
AJAX_URL = "https://kuressaareteater.ee/wp-admin/admin-ajax.php"
MONTHS_AHEAD = 6


def _field(block: str, cls: str) -> str:
    m = re.search(rf'class="item-calendar__{cls}"[^>]*>(.*?)</(?:div|h2)>', block, re.S)
    return " ".join(clean_text(m.group(1)).split()) if m else ""


# Teater annab etendusi ka mandril — jätame ainult Saare maakonna mängupaigad
SAARE_VENUE = re.compile(r"\b(?:" + SAARE_PLACES.pattern + r")\b", re.I)
SAARE_ADDRESS = re.compile(r"\b(kuressaare|saaremaa|saare maakond|saare mk|muhu)\b", re.I)


def in_saare(venue: str, address: str) -> bool:
    return bool(SAARE_VENUE.search(venue) or SAARE_ADDRESS.search(address))


def split_title(raw: str) -> tuple[str, str]:
    """"ABRUKA SÕDA Aarne Mägi" → ("ABRUKA SÕDA", "Aarne Mägi")."""
    m = re.match(r'^\s*[„“"«]\s*(.+?)\s*[“”"»]\s*(.*)$', raw)
    if m:
        return m.group(1), m.group(2)
    words = raw.split()
    n = 0
    for w in words:
        initial = re.fullmatch(r"[^\W\d_]\.", w)           # autori initsiaal "M."
        if initial or any(c.islower() for c in w):
            break
        n += 1
    if n == 0:
        return raw, ""
    return " ".join(words[:n]), " ".join(words[n:])


def parse(page: str, year: int | None = None) -> list[Event]:
    out = []
    for block in re.split(r'(?=<li[^>]*class="event-id-)', page)[1:]:
        d = re.search(r"(\d{1,2})\.\s*([a-zäöõü]+)", _field(block, "date").lower())
        title, author = split_title(_field(block, "title"))
        if not d or d.group(2) not in ET_MONTHS or not title:
            continue
        day, month = int(d.group(1)), ET_MONTHS[d.group(2)]
        start = date(year or infer_year(month, day), month, day).isoformat()
        t = re.search(r"(\d{1,2})[:.](\d{2})", _field(block, "time"))
        if t:
            start += f"T{int(t.group(1)):02d}:{t.group(2)}"
        link = re.search(r'item-calendar__title[^>]*>\s*<a[^>]*href="([^"]+)"', block)
        place = re.search(r'item-calendar__address[^>]*>\s*<strong>(.*?)</strong>', block, re.S)
        venue = clean_text(place.group(1)) if place else ""
        if venue and not in_saare(venue, _field(block, "address")):
            continue
        troupe = _field(block, "theater-name")
        kind = _field(block, "tipe")
        info = [author, troupe if troupe != NAME else "", _field(block, "duration")]
        if "ticket-status--all" in block:
            info.append("Välja müüdud")
        out.append(Event(
            title=title,
            start=start,
            all_day=not t,
            url=link.group(1) if link else LIST_URL,
            source=NAME,
            location=venue or NAME,
            description=" · ".join(x for x in info if x),
            raw_categories=[kind] if kind else ["Teater"],
        ))
    return out


def _html_in(answer: str) -> str:
    """Vastus on kas HTML või JSON, mille sees on HTML."""
    try:
        data = json.loads(answer)
    except ValueError:
        return answer

    def strings(x):
        if isinstance(x, str):
            yield x
        elif isinstance(x, dict):
            for v in x.values():
                yield from strings(v)
        elif isinstance(x, list):
            for v in x:
                yield from strings(v)

    return "\n".join(strings(data))


def fetch() -> list[Event]:
    """Jooksev kuu."""
    page = get(LIST_URL).text
    # Nupp "järgmine kuu" näitab aastat: data-month="2027-01" → praegune leht on eelmine kuu
    nxt = re.search(r'data-month="(\d{4})-(\d{2})"', page)
    year = None
    if nxt:
        year = int(nxt.group(1)) - (1 if nxt.group(2) == "01" else 0)
    out = parse(page, year)
    if 'class="event-id-' in page and 'item-calendar__date' not in page:
        raise RuntimeError("mängukava ei õnnestunud lugeda — lehe ülesehitus on muutunud?")
    if "calendar-block" not in page:
        raise RuntimeError("mängukava plokki ei leitud — lehe ülesehitus on muutunud?")
    return out


def fetch_next() -> list[Event]:
    """Järgmised kuud."""
    out: list[Event] = []
    y, m = today().year, today().month
    unknown = ""
    for _ in range(MONTHS_AHEAD):
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        # Leht ise küsib kuud GET-päringuga (parameetrid aadressis)
        r = get(
            AJAX_URL,
            params={"action": "post_handler", "month": f"{y}-{m:02d}", "post_type": "mangukava"},
            headers={"X-Requested-With": "XMLHttpRequest", "Referer": LIST_URL},
        )
        page = _html_in(r.text)
        events = [e for e in parse(page, y) if e.start.startswith(f"{y}-{m:02d}")]
        for e in events:
            e.source = NAME_NEXT
        out += events
        if not events and "calendar-empty" not in page and "item-calendar__date" not in page:
            unknown = " ".join(r.text.split())[:120]
    if not out and unknown:
        raise RuntimeError(f"järgmiste kuude vastus oli tundmatu: {unknown!r}")
    return out
