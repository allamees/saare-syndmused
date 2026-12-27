"""Püha Jakobi koguduse kuuteated (puha.eelk.ee, Joomla), HTML tabel.

  Nädalapäev | kuupäev  | kell  | Koguduseelu sündmus
  Pühapäev   | 06. dets.| 15.00 | Advendiaja 2. pühapäev. Jumalateenistus …
"""
from __future__ import annotations

import re
from datetime import date
from urllib.parse import unquote, urljoin

from bs4 import BeautifulSoup

from ..common import Event, get, today

NAME = "Püha Jakobi kogudus"
LIST_URL = "https://puha.eelk.ee/"
MONTHS = ["jaan", "veebr", "märts", "apr", "mai", "juun", "juul", "aug", "sept", "okt", "nov", "dets"]
DAYS = ["esmaspäev", "teisipäev", "kolmapäev", "neljapäev", "reede", "laupäev", "pühapäev"]
DATE_RE = re.compile(r"^(\d{1,2})\.\s*(" + "|".join(MONTHS) + r")", re.I)
TIME_RE = re.compile(r"^(\d{1,2})[.:](\d{2})")


def _date(weekday: str, day: int, month: int) -> date | None:
    options = []
    for year in (today().year - 1, today().year, today().year + 1):
        try:
            options.append(date(year, month, day))
        except ValueError:
            pass
    if weekday in DAYS:
        # nädalapäev loeb ainult lähiaja kuupäeva puhul: teadetes võib see olla vale
        options = [d for d in options
                   if d.weekday() == DAYS.index(weekday) and abs((d - today()).days) < 180] or options
    return min(options, key=lambda d: abs((d - today()).days)) if options else None


def parse(page: str, url: str) -> list[Event]:
    out: list[Event] = []
    for tr in BeautifulSoup(page, "lxml").find_all("tr"):
        cells = [re.sub(r"\s+", " ", c.get_text(" ").replace("\xa0", " ")).strip()
                 for c in tr.find_all(["td", "th"])]
        if len(cells) < 4:
            continue
        dm, tm = DATE_RE.match(cells[1]), TIME_RE.match(cells[2])
        if not dm or not tm:
            continue
        day = _date(cells[0].lower(), int(dm[1]), MONTHS.index(dm[2].lower()) + 1)
        text = re.sub(r"\s+([.,])", r"\1", cells[3])
        if not day or not text:
            continue
        # laused; "2. pühapäev" punkt lauset ei lõpeta
        parts = [p.strip(" .") for p in re.split(r"(?<!\d)\.\s+", text) if p.strip(" .")]
        title = next((p for p in parts if "teenistus" in p.lower()), parts[0])
        rest = ". ".join(p for p in parts if p != title)
        out.append(Event(
            title=title, description=rest, url=url, source=NAME,
            start=f"{day.isoformat()}T{int(tm[1]):02d}:{tm[2]}",
            location="Püha talvekirik" if "talvekirik" in text.lower() else "Püha Jakobi kirik",
            raw_categories=["Kirik"],
        ))
    return out


def fetch() -> list[Event]:
    soup = BeautifulSoup(get(LIST_URL).text, "lxml")
    links: list[str] = []
    for a in soup.select("a[href]"):
        href = urljoin(LIST_URL, a["href"])
        if "koguduse-teated" in unquote(href) and href not in links:
            links.append(href)
    out: list[Event] = []
    for url in links[:2]:           # uusim ja eelmine kuu
        out.extend(parse(get(url).text, url))
    if not out:
        raise RuntimeError("koguduse teadetest ei leitud sündmusi — lehe ülesehitus on muutunud?")
    return out
