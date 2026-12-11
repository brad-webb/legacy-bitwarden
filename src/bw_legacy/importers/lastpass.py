"""LastPass generic CSV from the browser extension."""

from __future__ import annotations

import re

from bw_legacy.errors import ExportError
from bw_legacy.importers.common import cell, decode_text, header_set, read_csv, refuse_known_container
from bw_legacy.models import Item, Vault
from bw_legacy.values import as_prose, humanize
from bw_legacy.vaultbuild import VaultBuilder, add_field, card_item, login_item, note_item, split_expiry

_HOW = """\
LastPass only exports from the browser extension, not from the website alone
and not from the phone app.

  1. Select the LastPass icon in the browser toolbar and log in.
  2. Account tab → Fix a problem yourself → Export vault items →
     Export data for use anywhere.
  3. Enter your master password and choose Continue.

In LastPass for Safari the file opens in a tab. Right-click that tab and
choose Save Page As… so you get a real .csv file. Attachments and one-time
codes are not included. A company admin can turn export off."""

_CARD_TYPES = {"credit card", "creditcard", "bank account", "bankaccount"}


def load_lastpass(raw: bytes, label: str) -> Vault:
    refuse_known_container(raw, label)
    text = decode_text(raw, label)
    headers, rows = read_csv(text, label)
    found = header_set(headers)
    if not {"url", "username", "password", "extra", "name", "grouping"} <= found:
        raise ExportError(
            f"{label} does not look like a LastPass CSV.\n"
            "The header should include url, username, password, extra, name, grouping.\n\n" + _HOW
        )
    builder = VaultBuilder("LastPass")
    for row in rows:
        builder.add(_row(builder, row))
    if not builder.vault.items:
        raise ExportError(f"{label} has a LastPass header but no items.")
    return builder.vault


def _row(builder: VaultBuilder, row: dict[str, str]) -> Item | None:
    name = cell(row, "name") or "(no name)"
    url = cell(row, "url") or ""
    username = cell(row, "username")
    password = cell(row, "password")
    extra = cell(row, "extra") or ""
    totp = cell(row, "totp")
    folder = builder.folder_id(cell(row, "grouping"))
    secure_note = url.strip().lower() in {"http://sn", "https://sn", "sn"}
    fields = _note_fields(extra) if secure_note else {}
    note_type = (fields.get("notetype") or "").strip().lower()
    notes = None if fields else as_prose(extra)
    if note_type in _CARD_TYPES or (secure_note and _looks_like_card(fields)):
        number = fields.get("number") or fields.get("account number")
        month, year = split_expiry(fields.get("expiration date") or fields.get("expires") or "")
        item = card_item(
            name,
            holder=fields.get("name on card") or fields.get("account name") or username,
            brand=fields.get("type") if note_type.startswith("credit") else None,
            number=number,
            exp_month=month,
            exp_year=year,
            code=fields.get("security code") or fields.get("cvv") or fields.get("cvc"),
            notes=fields.get("notes"),
            folder_id=folder,
        )
        used = {
            "notetype",
            "name on card",
            "account name",
            "type",
            "number",
            "account number",
            "expiration date",
            "expires",
            "security code",
            "cvv",
            "cvc",
            "notes",
            "language",
        }
        for key, value in fields.items():
            if key in used or not value.strip():
                continue
            add_field(item, humanize(key), value, other=True)
        return item
    if secure_note and not password and not username:
        item = note_item(name, notes or _plain_extra(fields, extra), folder_id=folder)
        for key, value in fields.items():
            if key in {"notetype", "language", "notes"} or not value.strip():
                continue
            add_field(item, humanize(key), value, other=True)
        return item
    item = login_item(
        name,
        username=username,
        password=password,
        uris=[] if secure_note else [url],
        totp=totp,
        notes=notes,
        folder_id=folder,
    )
    if fields:
        for key, value in fields.items():
            if key in {"notetype", "language", "notes"} or not value.strip():
                continue
            add_field(item, humanize(key), value, other=True)
    for key, value in row.items():
        if key in {"url", "username", "password", "extra", "name", "grouping", "fav", "totp"}:
            continue
        if not value.strip():
            continue
        add_field(item, humanize(key), value, other=True)
    return item


def _note_fields(extra: str) -> dict[str, str]:
    if "NoteType:" not in extra and "notetype:" not in extra.lower():
        return {}
    found: dict[str, str] = {}
    for line in extra.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        found[key.strip().lower()] = value.strip()
    return found


def _plain_extra(fields: dict[str, str], extra: str) -> str | None:
    if not fields:
        return as_prose(extra)
    notes = fields.get("notes")
    if notes:
        return notes
    lines = []
    for key, value in fields.items():
        if key in {"notetype", "language"} or not value:
            continue
        lines.append(f"{humanize(key)}: {value}")
    return "\n".join(lines) or None


def _looks_like_card(fields: dict[str, str]) -> bool:
    blob = " ".join(fields)
    return bool(re.search(r"number|card|cvv|security code", blob))
