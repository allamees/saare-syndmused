"""Kui allikas ei vasta, võetakse selle sündmused eelmisest events.json failist."""
from __future__ import annotations

import json
from pathlib import Path

from .common import Event


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def events_of(data: dict, name: str) -> list[Event]:
    """Eelmise faili sündmused, mille üks allikas on `name`."""
    out = []
    for d in data.get("events", []):
        src = next((s for s in d.get("sources", []) if s.get("name") == name), None)
        if not src:
            continue
        out.append(Event(
            title=d["title"], start=d["start"], url=src.get("url") or d.get("url", ""), source=name,
            end=d.get("end"), all_day=d.get("all_day", False), location=d.get("location", ""),
            price=d.get("price", ""), image=d.get("image", ""), description=d.get("description", ""),
            categories=list(d.get("categories", [])), theatre=d.get("theatre", False),
        ))
    return out


def data_date(data: dict, name: str) -> str:
    """Millal selle allika andmed viimati tegelikult saadi."""
    for s in data.get("sources", []):
        if s.get("name") == name and s.get("since"):
            return s["since"]
    return data.get("generated", "")
