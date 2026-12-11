"""Small text helpers shared by the importers. No network."""

from __future__ import annotations

import re
from datetime import datetime, timezone


def as_secret(value: object) -> str | None:
    """Keep a secret exactly, including leading or trailing spaces."""
    if value is None:
        return None
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return str(value)
    if not isinstance(value, str):
        return None
    if value == "":
        return None
    return value.replace("\r\n", "\n").replace("\r", "\n")


def as_prose(value: object) -> str | None:
    text = as_secret(value)
    if text is None:
        return None
    text = text.strip()
    return text or None


def humanize(key: str) -> str:
    text = key.replace("_", " ").replace("-", " ")
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return "Detail"
    return text[:1].upper() + text[1:]


def unix_to_iso(value: object) -> str | None:
    text = as_prose(value)
    if text is None:
        return None
    try:
        stamp = float(text)
    except ValueError:
        return text
    if stamp > 10_000_000_000:
        stamp = stamp / 1000.0
    if stamp < 1_000_000_000:
        return text
    try:
        moment = datetime.fromtimestamp(stamp, timezone.utc)
    except (OverflowError, OSError, ValueError):
        return text
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")
