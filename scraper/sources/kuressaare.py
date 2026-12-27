"""Kuressaare Laurentiuse koguduse postitused (kuressaare.eelk.ee/sundmused).

Kavad on vaba tekstina, iga sündmus algab nädalapäeva tähe ja kuupäevaga:

  N 31.12.      kell 18.00 Vana-aasta õhtu jumalateenistus armulauaga
  P 03.01.      Jõuluaja 2. pühapäev jumalateenistus armulauaga

Aastaarvu pole: sobib ainult see, mille puhul nädalapäev ja kuupäev klapivad.
"""
from __future__ import annotations

import re
from datetime import date
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from ..common import Event, get, today

NAME = "Kuressaare Laurentiuse kogudus"
HOME = "https://kuressaare.eelk.ee/"
LIST_URL = "https://kuressaare.eelk.ee/sundmused"
CHURCH = "Kuressaare Laurentiuse kirik"
MAX_POSTS = 12
DAYS = "ETKNRLP"
LINE_RE = re.compile(r"^([ETKNRLP])\s+(\d{1,2})\.\s?(\d{2})\.?(?=\s|$)\s*(.*)$")
TIME_RE = re.compile(r"^kell\s+(\d{1,2})[.:](\d{2})\s*", re.I)


def _date(letter: str, day: int, month: int) -> date | None:
    options = []
    for year in (today().year - 1, today().year, today().year + 1):
        try:
            d = date(year, month, day)
        except ValueError:
            continue
        if d.weekday() == DAYS.index(letter):
            options.append(d)
    return min(options, key=lambda d: abs((d - today()).days)) if options else None


def parse(page: str, url: str) -> list[Event]:
    soup = BeautifulSoup(page, "lxml")
    for tag in soup.select("script, style, nav, header, footer, form"):
        tag.decompose()
    for tag in soup.find_all(["br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4"]):
        tag.insert_before("\n")
        tag.insert_after("\n")
    out: list[Event] = []
    for line in soup.get_text().replace("\xa0", " ").split("\n"):
        line = re.sub(r"\s+", " ", line).strip()
        m = LINE_RE.match(line)
        if not m:
            continue
        day = _date(m[1], int(m[2]), int(m[3]))
        rest = m[4]
        tm = TIME_RE.match(rest)
        if tm:
            rest = rest[tm.end():]
        title = rest.strip(" .,;–-")
        if not day or not title:
            continue
        # pühapäevane teenistus ilma kellaajata algab tavapäraselt 11.00
        clock = (int(tm[1]), tm[2]) if tm else (11, "00") if m[1] == "P" and "teenistus" in title else None
        low = title.lower()
        place = "Abruka kabel" if "abruka" in low else "Kauba 5, Kuressaare" if "kauba" in low else CHURCH
        out.append(Event(
            title=title, url=url, source=NAME, location=place, all_day=not clock,
            start=day.isoformat() + (f"T{clock[0]:02d}:{clock[1]}" if clock else ""),
            raw_categories=["Kirik"],
        ))
    return out


def fetch() -> list[Event]:
    links: list[str] = []
    for page in (LIST_URL, HOME):
        for a in BeautifulSoup(get(page).text, "lxml").select("a[href]"):
            url = urljoin(page, a["href"]).split("#")[0]
            parts = urlsplit(url)
            if parts.netloc == "kuressaare.eelk.ee" and re.fullmatch(r"/sundmused/[^/]+/?", parts.path):
                if url not in links:
                    links.append(url)
    if not links:
        raise RuntimeError("sündmuste lehelt ei leitud postituste linke — lehe ülesehitus on muutunud?")
    out: list[Event] = []
    for url in links[:MAX_POSTS]:
        try:
            out.extend(parse(get(url).text, url))
        except Exception as e:                  # üks vigane postitus ei peata teisi
            print(f"    ! {url}: {e}")
    return out
