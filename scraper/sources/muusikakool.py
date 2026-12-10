"""Kuressaare Muusikakool — kooli enda kalender (kmk.edu.ee/kalender), HTML.

Lehel on kõik sündmused ühes nimekirjas:
  <article class="km-event"> … <h3><a href=…>Pealkiri</a></h3>
  <p>04.12.2026</p><p>Algus 18:00 · Komandandi tn 9, Kuressaare</p>
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..common import Event, clean_text, get
from .teataja import INESSIVE, PLACE_IN_TEXT

NAME = "Kuressaare Muusikakool"
LIST_URL = "https://kuressaaremuusikakool.ee/kalender/"
DEFAULT_PLACE = "Kuressaare Muusikakool"

# Kooli sisemised kirjed, mis pole publikule mõeldud
SKIP = re.compile(r"eksam|arvestus|vastuvõtukatse|koosolek|tunniplaan|puhkus|vaheaeg", re.I)
DATE_RE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})")
TIME_RE = re.compile(r"(\d{1,2})[:.](\d{2})")
KAPIITLISAAL = re.compile(r"kapiitlisaal", re.I)


def _place(title: str, extra: str) -> str:
    if extra:
        return extra
    if KAPIITLISAAL.search(title):
        return "Kuressaare loss kapiitlisaal"
    m = PLACE_IN_TEXT.search(title)
    if m:
        place = m.group(1)
        for a, b in INESSIVE:
            place = re.sub(a + r"$", b, place)
        return place
    return DEFAULT_PLACE


def fetch() -> list[Event]:
    html = get(LIST_URL).text
    # Lehe HTML on katkine (sündmused on üksteise sees), seepärast lõikame
    # iga <article> eraldi tükiks ja loeme ainult selle tüki.
    chunks = html.split('<article class="km-event"')[1:]
    out: list[Event] = []
    for chunk in chunks:
        chunk = re.sub(r'src="data:[^"]*"', "", chunk.split("</article>")[0])
        art = BeautifulSoup('<article class="km-event"' + chunk, "lxml")
        a = art.select_one("h3 a")
        if not a:
            continue
        title = clean_text(a.get_text(" "))
        if not title or SKIP.search(title):
            continue
        texts = [p.get_text(" ", strip=True) for p in art.select(".km-event-copy p")]
        dm = next((DATE_RE.search(t) for t in texts if DATE_RE.search(t)), None)
        if not dm:
            continue
        d, mo, y = (int(x) for x in dm.groups())
        day = f"{y:04d}-{mo:02d}-{d:02d}"
        time_line = next((t for t in texts if t.lower().startswith("algus")), "")
        head, _, extra = time_line.partition("·")
        tm = TIME_RE.search(head)
        start = f"{day}T{int(tm.group(1)):02d}:{tm.group(2)}" if tm else day
        out.append(Event(
            title=title,
            start=start,
            all_day=not tm,
            url=a.get("href", ""),
            source=NAME,
            location=_place(title, clean_text(extra)),
            raw_categories=["Muusika"],
        ))
    return out
