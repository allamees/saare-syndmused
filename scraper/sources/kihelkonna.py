"""Kihelkonna koguduse kirikukalender (kihelkonnakogudus.ee, Google Sites), HTML.

  <h2>Jaanuar 2027</h2>
  <li>P 10. jaanuaril kell 10.00 Kolmekuningapäeva jumalateenistus … PASTORAADIS</li>
  <p>kell 12.00 pühapäevakool pastoraadis</p>        ← sama päeva lisasündmus

Google Sites poolitab vahel numbreid ("2 5. detsembril", "202 6").
"""
from __future__ import annotations

import re
from datetime import date

from bs4 import BeautifulSoup

from ..common import Event, get

NAME = "Kihelkonna kogudus"
LIST_URL = "https://www.kihelkonnakogudus.ee/"

MONTHS = ["jaan", "veebr", "märts", "apr", "mai", "juun", "juul", "aug", "sept", "okt", "nov", "dets"]
HEADING_RE = re.compile(r"^(" + "|".join(MONTHS) + r")[a-z]*(20\d\d)$")
NUM = r"(\d(?: ?\d)?)"
DATE_RE = re.compile(r"^\W*(?:[ETKNRLP] )?" + NUM + r" ?\. ?(" + "|".join(MONTHS) + r")\w*", re.I)
TIME_RE = re.compile(r"\bkell " + NUM + r" ?[.:] ?(\d ?\d)\b")


def _place(text: str) -> str:
    low = text.lower()
    if "pastoraadis" in low:
        return "Kihelkonna pastoraat"
    if "kalmistul" in low:
        return "Kihelkonna kalmistu"
    if "kirikus" in low:
        return "Kihelkonna kirik"
    m = re.search(r"(\w+) külas", text)
    return f"{m[1]} küla" if m else "Kihelkonna kogudus"


def parse(page: str) -> list[Event]:
    soup = BeautifulSoup(page, "lxml")
    out: list[Event] = []
    year = day = None
    for el in soup.find_all(["h1", "h2", "h3", "li", "p"]):
        if el.find_parent(["li", "h1", "h2", "h3"]):
            continue
        text = re.sub(r"\s+", " ", el.get_text().replace("\u200b", "")).strip()
        if m := HEADING_RE.match(text.replace(" ", "").lower()):
            year, day = int(m[2]), None
            continue
        if not year:
            continue
        if m := DATE_RE.match(text):
            try:
                day = date(year, MONTHS.index(m[2].lower()) + 1, int(m[1].replace(" ", "")))
            except ValueError:
                day = None
                continue
            text = text[m.end():].strip()
        elif not text.startswith("kell "):
            continue
        tm = TIME_RE.search(text)
        if not day or not tm:
            continue
        rest = text[tm.end():]
        title = re.sub(r"\b(PASTORAADIS|KIRIKUS)\b", " ", rest)
        title = re.sub(r"\s+", " ", title).strip(" ,.;:–-")
        if not title:
            continue
        hh, mm = int(tm[1].replace(" ", "")), tm[2].replace(" ", "")
        out.append(Event(
            title=title[0].upper() + title[1:], start=f"{day.isoformat()}T{hh:02d}:{mm}",
            url=LIST_URL, source=NAME, location=_place(rest), raw_categories=["Kirik"],
        ))
    return out


def fetch() -> list[Event]:
    out = parse(get(LIST_URL).text)
    if not out:
        raise RuntimeError("kirikukalendrist ei leitud ühtegi kirjet — lehe ülesehitus on muutunud?")
    return out
