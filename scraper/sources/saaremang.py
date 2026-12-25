"""Saare Mäng — sasku ja koroona võistluskalender (saaremang.ee), HTML.

Detsember–veebruar on tabelites, hilisemad kuud tavaliste lõikudena, seepärast
loetakse lehe teksti: iga sündmus algab kuupäevaga PP.KK.AAAA.

  04.12.2026 | Sasku paarismängu turniir … Kuressaare Päevakeskuses, algus 18.45
               Osalustasu 7 eurot ja klubiliikmetel 5 eurot.

Kaasatakse ainult Saare maakonnas toimuvad võistlused.
"""
from __future__ import annotations

import re
from datetime import date

from bs4 import BeautifulSoup

from ..common import _PLACES, Event, get

NAME = "Saare Mäng"
LIST_URL = "https://saaremang.ee/blog/76-2/"

DATE_RE = re.compile(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})\b")
TIME_RE = re.compile(r"(?:algus\w*|kell)\s*:?\s*(?:kell\s*)?(\d{1,2})[.:](\d{2})", re.I)
FEE_RE = re.compile(r"osalustasu.*", re.I)
MONTH_RE = re.compile(
    r"^(jaanuar|veebruar|märts|aprill|mai|juuni|juuli|august|september|oktoober|november|detsember)\b", re.I
)
# Saare maakonna kohanimi + võimalik hoone: "Muhu Spordihallis", "Kärla rahvamajas"
PLACE_RE = re.compile(
    r"\b(?:" + "|".join(sorted(_PLACES - {"saare", "saaremaa", "eesti"}, key=len, reverse=True)) + r")\b"
    r"(?:\s+[\w-]*(?:maja|hall|keskus|hoone|kool|saal|klubi)\w*)?",
    re.I,
)
# seesütlev → nimetav
ENDINGS = [("majas", "maja"), ("hallis", "hall"), ("keskuses", "keskus"), ("hoones", "hoone"),
           ("koolis", "kool"), ("saalis", "saal"), ("klubis", "klubi")]


def _lines(page: str) -> list[str]:
    soup = BeautifulSoup(page, "lxml")
    body = soup.select_one(".entry-content") or soup.select_one("article") or soup.body
    if body is None:
        return []
    for tag in body.select("script, style"):
        tag.decompose()
    # reavahetus ainult plokkide piirile, et <strong> jms ei poolitaks kuupäeva
    for tag in body.find_all(["br", "p", "div", "tr", "td", "th", "li", "h1", "h2", "h3", "h4", "figure", "table"]):
        tag.insert_before("\n")
        tag.insert_after("\n")
    text = body.get_text().replace("\xa0", " ").replace("\u200b", "")
    return [s for s in (re.sub(r"\s+", " ", line).strip() for line in text.split("\n")) if s]


def _blocks(lines: list[str]):
    """Rühmitab read: kuupäevaga algav rida + sellele järgnevad read."""
    block: list[str] = []
    for line in lines:
        if DATE_RE.match(line) or MONTH_RE.match(line):
            if block:
                yield block
            block = [line] if DATE_RE.match(line) else []
        elif block:
            block.append(line)
    if block:
        yield block


def parse(page: str) -> list[Event]:
    out: list[Event] = []
    for block in _blocks(_lines(page)):
        m = DATE_RE.match(block[0])
        try:
            day = date(int(m[3]), int(m[2]), int(m[1]))
        except ValueError:          # nt "00.04.2027" — kuupäev veel selgumata
            continue
        text = " ".join([block[0][m.end():]] + block[1:]).strip(" |–-")
        fee = FEE_RE.search(text)
        price = ""
        if fee:
            sums = re.findall(r"(\d+)[.\s]*(?:eurot|€)", fee[0])[:2]
            price = " / ".join(f"{s} €" for s in sums)
            text = text[: fee.start()]
        place_m = PLACE_RE.search(text)
        if not place_m:             # väljaspool maakonda või koht märkimata
            continue
        place = place_m[0]
        for a, b in ENDINGS:
            place = re.sub(a + r"$", b, place)
        tm = TIME_RE.search(text)
        title = text[: tm.start()] if tm else text
        title = title.replace(place_m[0], " ")
        title = re.sub(r"\s+", " ", title)
        title = re.sub(r"\s+([,.])", r"\1", title).strip(" ,.;:–-")
        if not title:
            continue
        start = day.isoformat() + (f"T{int(tm[1]):02d}:{tm[2]}" if tm else "")
        out.append(Event(
            title=title, start=start, all_day=not tm, url=LIST_URL, source=NAME,
            location=place, price=price, raw_categories=["Sport"],
        ))
    return out


def fetch() -> list[Event]:
    out = parse(get(LIST_URL).text)
    if not out:
        raise RuntimeError("võistluskalendrist ei leitud ühtegi sündmust — lehe ülesehitus on muutunud?")
    return out
