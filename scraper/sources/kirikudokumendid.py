"""Koguduste teenistuste kavad Google'i dokumentidest (Valjala, Muhu, Kaarma).

  Pühapäev, 6. detsember
  Kell 11.00 Missa (pastoraadi II korrus - talvekirikus)
  Advendiaja 2. pühapäev
  <kirjakoht …>

Dokumendi link otsitakse iga kord koguduse veebilehelt (uuel aastal võib dokument
vahetuda); kui linki ei leita, kasutatakse teadaolevat. Aastaarvu tekstis pole:
valitakse see, mille puhul nädalapäev ja kuupäev klapivad.
"""
from __future__ import annotations

import re
from datetime import date

from ..common import Event, get, today

DOC_RE = re.compile(r"docs\.google\.com/document/d/([\w-]{20,})")
MONTHS = ["jaan", "veebr", "märts", "apr", "mai", "juun", "juul", "aug", "sept", "okt", "nov", "dets"]
DAYS = ["esmaspäev", "teisipäev", "kolmapäev", "neljapäev", "reede", "laupäev", "pühapäev"]
DATE_RE = re.compile(r"^(" + "|".join(DAYS) + r")\w*,?\s+(\d{1,2})\.\s*(" + "|".join(MONTHS) + r")\w*", re.I)
TIME_RE = re.compile(r"^kell\s+(\d{1,2})[.:](\d{2})(?:\[\d+\])?\s*(.*)", re.I)
VERSE_RE = re.compile(r"\b[A-ZÕÄÖÜ][a-zõäöü]{0,3}\s?\d+:\d+")

PARISHES = {
    "valjala": ("https://valjala.eelk.ee/", "1pNQHMSQmBZQpfTjoMZNaspKhlGg_d-wmOfu2QdD3gxY", "Valjala kirik"),
    "muhu": ("https://muhu.eelk.ee/", "1Hh6uSrCnkg7ODi5RxWUynVyxovrbVbDiNpMQS-ybcFU", "Muhu Katariina kirik"),
    "kaarma": ("https://kaarma.eelk.ee/", "1H1VPGXadfZcOSHQpQFfPZm8tfr4pCuHGSVXs2xx3mU8", "Kaarma kirik"),
}


def _date(weekday: str, day: int, month: int) -> date | None:
    options = []
    for year in (today().year - 1, today().year, today().year + 1):
        try:
            options.append(date(year, month, day))
        except ValueError:
            pass
    # nädalapäev loeb ainult lähiaja kuupäeva puhul: dokumendis võib see olla vale
    options = [d for d in options
               if d.weekday() == DAYS.index(weekday) and abs((d - today()).days) < 180] or options
    return min(options, key=lambda d: abs((d - today()).days)) if options else None


def parse(text: str, url: str, church: str, source: str) -> list[Event]:
    lines = [s.strip() for s in text.replace("\ufeff", "").splitlines()]
    out: list[Event] = []
    day = None
    for i, line in enumerate(lines):
        if m := DATE_RE.match(line):
            day = _date(m[1].lower(), int(m[2]), MONTHS.index(m[3].lower()) + 1)
            continue
        m = TIME_RE.match(line)
        if not m or not day:
            continue
        rest = m[3]
        notes = []
        for extra in lines[i + 1:]:
            if not extra or extra.startswith("_") or DATE_RE.match(extra) or TIME_RE.match(extra):
                break
            if VERSE_RE.search(extra) or extra.startswith("Vaata,"):
                break
            notes.append(extra)
        paren = re.search(r"\(([^)]*)\)", rest)
        where = paren[1].lower() if paren else ""
        place = church
        chapel = re.search(r"\b([A-ZÕÄÖÜ]\w+) kabelis\b", rest)
        if chapel:
            place = f"{chapel[1]} kabel"
        elif "või pastoraa" in where:
            place += " või pastoraat"
        elif "pastoraa" in where or "talvekirik" in where:
            place = church.replace(" kirik", " talvekirik (pastoraat)")
        title = re.sub(r"\([^)]*\)", " ", rest)
        title = re.sub(r"\[\d+\]", "", title)
        if chapel:
            title = title.replace(chapel[0], " ")
        title = re.sub(r"\s\S+ \S+ koguduses\b", " ", title)
        title = re.sub(r"\s+", " ", title).strip(" .,;–-") or "Jumalateenistus"
        out.append(Event(
            title=title[0].upper() + title[1:], start=f"{day.isoformat()}T{int(m[1]):02d}:{m[2]}",
            url=url, source=source, location=place, description="; ".join(notes[:2]),
            raw_categories=["Kirik"],
        ))
    return out


def _fetch(key: str) -> list[Event]:
    home, doc_id, church = PARISHES[key]
    try:
        found = DOC_RE.search(get(home).text)
        doc_id = found[1] if found else doc_id
    except Exception as e:                      # veebileht maas — proovime teadaolevat dokumenti
        print(f"    ! {home}: {e}")
    r = get(f"https://docs.google.com/document/d/{doc_id}/export?format=txt")
    r.encoding = "utf-8"
    out = parse(r.text, home, church, f"{key.title()} kogudus")
    if not out:
        raise RuntimeError("dokumendist ei leitud ühtegi teenistust — kuju on teistsugune?")
    return out


SOURCES = [(f"{k.title()} kogudus", v[0], lambda k=k: _fetch(k)) for k, v in PARISHES.items()]
