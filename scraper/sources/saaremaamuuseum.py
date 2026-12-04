"""Saaremaa Muuseum — sündmuste leht (saaremaamuuseum.ee/sundmused), HTML.

Iga sündmus:
  <div class="event"> … <h3 class="title"><a href=…>Pealkiri</a></h3>
  <div class="period">11. detsember 18.30</div>
  <div class="branches"><span title="Kuressaare linnusmuuseum">…</span></div>

Aja kujud:
  "11. detsember 18.30"
  "26. detsember 12.00 – 16.00"
  "13. september 2026 12.00 – 9. mai 2027"
  "21. jaanuar 2026 – 31. märts 2027"
"""
from __future__ import annotations

import html
import re

from ..common import ET_MONTHS, Event, clean_text, get, infer_year

NAME = "Saaremaa Muuseum"
LIST_URL = "https://saaremaamuuseum.ee/sundmused/"

EVENT_RE = re.compile(r'<div class="event">(.*?)</div></div>', re.S)
TITLE_RE = re.compile(r'<h3 class="title"><a href="([^"]*)">(.*?)</a>', re.S)
PERIOD_RE = re.compile(r'<div class="period">(.*?)</div>', re.S)
BRANCH_RE = re.compile(r'title="([^"]+)"')
PART_RE = re.compile(r"(?:(\d{1,2})\.\s*([a-zõäöü]+)(?:\s+(\d{4}))?)?\s*(?:(\d{1,2})[.:](\d{2}))?", re.I)

# Filiaali nimi → koht rakenduses
PLACES = {
    "Kuressaare linnusmuuseum": "Kuressaare linnus",
    "Saaremaa Muuseum": "Kuressaare linnus",
    "Mihkli talumuuseum": "Mihkli talumuuseum, Viki",
    "Aavikute majamuuseum": "Aavikute majamuuseum, Kuressaare",
}


def _part(s: str):
    """'13. september 2026 12.00' → (päev, kuu, aasta|None, 'HH:MM'|None)."""
    m = PART_RE.fullmatch(s.strip())
    if not m:
        return None
    day, month, year, hh, mm = m.groups()
    mon = ET_MONTHS.get((month or "").lower())
    if day and not mon:
        return None
    t = f"{int(hh):02d}:{mm}" if hh else None
    return (int(day) if day else None, mon, int(year) if year else None, t)


def _iso(day: int, mon: int, year: int | None, t: str | None) -> str:
    y = year or infer_year(mon, day)
    d = f"{y:04d}-{mon:02d}-{day:02d}"
    return f"{d}T{t}" if t else d


def _period(text: str) -> tuple[str, str | None, bool] | None:
    parts = [p for p in re.split(r"\s*[–-]\s*", text.strip()) if p]
    a = _part(parts[0]) if parts else None
    if not a or not a[0]:
        return None
    b = _part(parts[1]) if len(parts) > 1 else None
    day, mon, year, t = a
    if b and not b[0] and b[3]:                     # "12.00 – 16.00": sama päev
        return _iso(day, mon, year, t), _iso(day, mon, year, b[3]), False
    if b and b[0]:                                  # mitmepäevane
        end_year = b[2] or infer_year(b[1], b[0])
        start_year = year or (end_year if (mon, day) <= (b[1], b[0]) else end_year - 1)
        # pika perioodi kellaaeg on pigem lahtiolek, mitte algus → kogu päev
        return _iso(day, mon, start_year, None), _iso(b[0], b[1], end_year, None), True
    return _iso(day, mon, year, t), None, not t


def fetch() -> list[Event]:
    page = get(LIST_URL).text
    out: list[Event] = []
    for m in EVENT_RE.finditer(page):
        block = m.group(1)
        tm, pm = TITLE_RE.search(block), PERIOD_RE.search(block)
        if not tm or not pm:
            continue
        per = _period(html.unescape(pm.group(1)))
        if not per:
            continue
        start, end, all_day = per
        title = clean_text(html.unescape(re.sub(r"<[^>]+>", "", tm.group(2))))
        branches = BRANCH_RE.findall(block)
        place = PLACES.get(branches[0], branches[0]) if branches else "Kuressaare linnus"
        if re.search(r"(?i)näitus|giidituur|ekskursioon", title):
            raw = ["Näitus"]
        elif re.search(r"(?i)klubi|loeng|esitlus|konverents", title):
            raw = ["Koolitus"]
        else:
            raw = []
        out.append(Event(
            title=title,
            start=start,
            end=end,
            all_day=all_day,
            url=tm.group(1) or LIST_URL,
            source=NAME,
            location=place,
            raw_categories=raw,
        ))
    return out
