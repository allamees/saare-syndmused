"""Õigeusu teenistused Saaremaal ja Muhus (eoc.ee, EAÕK kuukavad).

  Kuressaare Püha Nikolai kirik:
  P 06.12. kl 10.00 liturgia, kiriku templipüha
  Tornimäe Neitsi Maria kaitsmise kirik:
  Pühap. 20.12. kell 10.00 – liturgia

Kava on kogu Pärnu ja Saare piiskopkonna kohta; võetakse ainult allpool loetletud kirikud.
"""
from __future__ import annotations

import re
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..common import Event, get, today

NAME = "Õigeusu kirik (EAÕK)"
LIST_URL = "https://www.eoc.ee/koguduste-uudised/"
CHURCHES = ["Muhu-Rinsi", "Muhu-Hellamaa", "Reomäe", "Piila", "Pärsama", "Metsküla", "Tornimäe",
            "Laimjala", "Lümanda", "Levala", "Ööriku", "Mustjala", "Kuressaare"]
TITLE_RE = re.compile(r"teenistused\s+pärnu\s+ja\s+saare", re.I)
ENTRY_RE = re.compile(
    r"(?:\b(?P<wd>[ETKNRLP]|Esmasp|Teisip|Kolmap|Neljap|Reede|Laup|Pühap)\.?\s+)?"
    r"\b(?P<d>\d{1,2})\.(?P<m>\d{2})\.?\s*(?:kl|kell)\.?\s*(?P<h>\d{1,2})[.:](?P<min>\d{2})\s*[–-]?\s*"
)
WEEKDAY = {"e": 0, "t": 1, "k": 2, "n": 3, "r": 4, "l": 5, "p": 6,
           "esmasp": 0, "teisip": 1, "kolmap": 2, "neljap": 3, "reede": 4, "laup": 5, "pühap": 6}


def _date(wd: str | None, d: int, m: int) -> date | None:
    options = []
    for year in (today().year - 1, today().year, today().year + 1):
        try:
            options.append(date(year, m, d))
        except ValueError:
            pass
    if wd:
        options = [x for x in options
                   if x.weekday() == WEEKDAY[wd.lower()] and abs((x - today()).days) < 180] or options
    return min(options, key=lambda x: abs((x - today()).days)) if options else None


def parse(page: str, url: str) -> list[Event]:
    soup = BeautifulSoup(page, "lxml")
    body = soup.select_one(".entry-content") or soup.select_one("article") or soup.body
    if body is None:
        return []
    for tag in body.find_all(["br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4"]):
        tag.insert_before("\n")
        tag.insert_after("\n")
    out: list[Event] = []
    place = None
    for line in body.get_text().replace("\xa0", " ").split("\n"):
        line = re.sub(r"\s+", " ", line).strip()
        entries = list(ENTRY_RE.finditer(line))
        head = line[: entries[0].start()] if entries else line
        if re.search(r"kirik|kabel|palvela", head, re.I):       # uus kirik → uus plokk
            name = next((c for c in CHURCHES if c.lower() in head.lower()), None)
            place = f"{name} õigeusu kirik" if name else None
        if not place:
            continue
        for i, m in enumerate(entries):
            end = entries[i + 1].start() if i + 1 < len(entries) else len(line)
            title = line[m.end():end].strip(" .,;–-")
            day = _date(m["wd"], int(m["d"]), int(m["m"]))
            if not title or not day or "ei toimu" in title.lower():
                continue
            out.append(Event(
                title=title[0].upper() + title[1:], url=url, source=NAME, location=place,
                start=f"{day.isoformat()}T{int(m['h']):02d}:{m['min']}", raw_categories=["Kirik"],
            ))
    return out


def fetch() -> list[Event]:
    soup = BeautifulSoup(get(LIST_URL).text, "lxml")
    links: list[str] = []
    for a in soup.select("a[href]"):
        href = urljoin(LIST_URL, a["href"])
        if TITLE_RE.search(a.get_text(" ", strip=True)) or "rnu-ja-saare-piiskopkonnas" in href:
            if href not in links:
                links.append(href)
    out: list[Event] = []
    for url in links[:2]:           # jooksev ja eelmine kuukava
        out.extend(parse(get(url).text, url))
    if not out:
        raise RuntimeError("kuukavast ei leitud Saaremaa teenistusi — lehe ülesehitus on muutunud?")
    return out
