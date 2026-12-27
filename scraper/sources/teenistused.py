"""Korduvad teenistused failist teenistused.txt (kogudused, kel pole kuupäevadega kalendrit).

Rea kuju:  Päev | Kell | Nimi | Koht | Link
Päev:      P (iga pühapäev), L (iga laupäev), "P 1,3" (kuu 1. ja 3.), "P 2,v" (2. ja viimane)
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from ..common import Event, today

NAME = "Korduvad teenistused"
FILE = Path(__file__).resolve().parents[2] / "teenistused.txt"
DAYS_AHEAD = 60
WEEKDAYS = "ETKNRLP"


def _matches(d: date, weeks: list[str]) -> bool:
    if not weeks:
        return True
    last = (d + timedelta(days=7)).month != d.month
    return str((d.day - 1) // 7 + 1) in weeks or ("v" in weeks and last)


def fetch() -> list[Event]:
    if not FILE.exists():
        return []
    out: list[Event] = []
    for nr, line in enumerate(FILE.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")] + [""] * 5
        rule, time, title, place, link = parts[:5]
        try:
            day, _, weeks = rule.partition(" ")
            wd = WEEKDAYS.index(day.upper()) if len(day) == 1 else -1
            hh, mm = (int(x) for x in time.replace(":", ".").split("."))
            if wd < 0 or not title or not (0 <= hh < 24 and 0 <= mm < 60):
                raise ValueError
        except ValueError:
            print(f"    ! teenistused.txt rida {nr} on vigane — jäetakse vahele")
            continue
        wanted = [w for w in weeks.replace(" ", "").lower().split(",") if w]
        for i in range(DAYS_AHEAD):
            d = today() + timedelta(days=i)
            if d.weekday() == wd and _matches(d, wanted):
                out.append(Event(
                    title=title, start=f"{d.isoformat()}T{hh:02d}:{mm:02d}", url=link,
                    source=NAME, location=place, raw_categories=["Kirik"],
                ))
    return out
