"""Kuressaare Laurentiuse koguduse postitused (kuressaare.eelk.ee/sundmused).

Kavad on vaba tekstina, iga sündmus algab nädalapäeva tähe ja kuupäevaga:

  N 31.12.      kell 18.00 Vana-aasta õhtu jumalateenistus armulauaga
  P 03.01.      Jõuluaja 2. pühapäev jumalateenistus armulauaga

Aastaarvu pole: sobib ainult see, mille puhul nädalapäev ja kuupäev klapivad.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from ..common import Event, get, today

NAME = "Kuressaare Laurentiuse kogudus"
HOME = "https://kuressaare.eelk.ee/"
LIST_URL = "https://kuressaare.eelk.ee/sundmused"
CHURCH = "Kuressaare Laurentiuse kirik"
MAX_POSTS = 12
SITEMAP = "https://kuressaare.eelk.ee/sitemap.xml"
FILE = Path(__file__).resolve().parents[2] / "kuressaare.txt"     # käsitsi antud postitused
DAYS = "ETKNRLP"
LINE_RE = re.compile(r"^([ETKNRLP])\s+(\d{1,2})\.\s?(\d{2})\.?(?=\s|$)\s*(.*)$")
TIME_RE = re.compile(r"^kell\s*(\d ?\d?)\s*[.:]\s*(\d ?\d)\s*", re.I)
DATE_START = re.compile(r"^[ETKNRLP]\s+\d{1,2}\.\s?\d{2}")
# rida on pooleli: kuupäeva järel pole veel nime või lõpus on üksik arv / "kell"
UNFINISHED = re.compile(r"^[ETKNRLP] \d{1,2}\. ?\d{2}\.?(?: ?kell)?(?: ?[\d .:]+)?$|(?: kell| \d{1,2})$", re.I)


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


def _lines(soup: BeautifulSoup) -> list[str]:
    """Tekstiread. Reavahetus HTML-i lähtekoodis on tavaline tühik — rea lõpetab ainult plokk."""
    for node in soup.find_all(string=True):
        if "\n" in node or "\r" in node:
            node.replace_with(re.sub(r"[\r\n]+", " ", node))
    for tag in soup.find_all(["br", "p", "div", "li", "tr", "h1", "h2", "h3", "h4"]):
        tag.insert_before("\n")
        tag.insert_after("\n")
    text = soup.get_text().replace("\xa0", " ").replace("\u200b", "")
    raw = [x for x in (re.sub(r"\s+", " ", ln).strip() for ln in text.split("\n")) if x]
    # poolikuks jäänud sündmuse rida liidetakse järgmisega
    out: list[str] = []
    for line in raw:
        prev = out[-1] if out else ""
        if (DATE_START.match(prev) and not DATE_START.match(line)
                and (UNFINISHED.search(prev) or line[0] in ".,:" or line[0].islower())):
            out[-1] = re.sub(r" (?=[.,:])", "", f"{prev} {line}")
        else:
            out.append(line)
    return out


def parse(page: str, url: str) -> list[Event]:
    soup = BeautifulSoup(page, "lxml")
    for tag in soup.select("script, style, nav, header, footer, form"):
        tag.decompose()
    out: list[Event] = []
    for line in _lines(soup):
        m = LINE_RE.match(line)
        if not m:
            continue
        day = _date(m[1], int(m[2]), int(m[3]))
        rest = m[4]
        tm = TIME_RE.match(rest)
        if tm:
            rest = rest[tm.end():]
        title = re.sub(r"\s+(?=[.,:](?:\s|$))", "", rest).strip(" .,;–-")
        if not day or not title:
            continue
        # pühapäevane teenistus ilma kellaajata algab tavapäraselt 11.00
        clock = (int(tm[1].replace(" ", "")), tm[2].replace(" ", "")) if tm else (11, "00") if m[1] == "P" and "teenistus" in title else None
        low = title.lower()
        place = "Abruka kabel" if "abruka" in low else "Kauba 5, Kuressaare" if "kauba" in low else CHURCH
        out.append(Event(
            title=title, url=url, source=NAME, location=place, all_day=not clock,
            start=day.isoformat() + (f"T{clock[0]:02d}:{clock[1]}" if clock else ""),
            raw_categories=["Kirik"],
        ))
    return out


def _is_post(url: str) -> bool:
    parts = urlsplit(url)
    return parts.netloc == "kuressaare.eelk.ee" and bool(re.fullmatch(r"/sundmused/[^/]+/?", parts.path))


def _manual() -> list[str]:
    if not FILE.exists():
        return []
    lines = FILE.read_text(encoding="utf-8-sig").splitlines()
    return [s.strip() for s in lines if s.strip().startswith("https://")]


def _sitemap(url: str = SITEMAP, depth: int = 0) -> list[tuple[str, str]]:
    """(muutmise aeg, aadress) — saidikaart võib viidata alamkaartidele."""
    soup = BeautifulSoup(get(url).text, "xml")
    out: list[tuple[str, str]] = []
    for node in soup.find_all("sitemap"):
        if depth == 0 and node.loc:
            out.extend(_sitemap(node.loc.text.strip(), 1))
    for node in soup.find_all("url"):
        if node.loc and _is_post(node.loc.text.strip()):
            out.append((node.lastmod.text if node.lastmod else "", node.loc.text.strip()))
    return out


def fetch() -> list[Event]:
    found: list[str] = []
    for page in (LIST_URL, HOME):
        try:
            for a in BeautifulSoup(get(page).text, "lxml").select("a[href]"):
                url = urljoin(page, a["href"]).split("#")[0]
                if _is_post(url):
                    found.append(url)
        except Exception as e:
            print(f"    ! {page}: {e}")
    try:
        found += [url for _, url in sorted(_sitemap(), reverse=True)]
    except Exception as e:
        print(f"    ! {SITEMAP}: {e}")
    links = list(dict.fromkeys(_manual() + list(dict.fromkeys(found))[:MAX_POSTS]))
    if not links:
        raise RuntimeError("postituste linke ei leitud — lisa aadress faili kuressaare.txt")
    out: list[Event] = []
    for url in links:
        try:
            out.extend(parse(get(url).text, url))
        except Exception as e:                  # üks vigane postitus ei peata teisi
            print(f"    ! {url}: {e}")
    if not out:
        raise RuntimeError(f"{len(links)} postitusest ei leitud ühtegi kuupäevaga rida")
    return out
