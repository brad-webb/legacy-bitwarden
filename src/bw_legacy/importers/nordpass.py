"""NordPass CSV from the desktop app or the web vault."""

from __future__ import annotations

import json

from bw_legacy.errors import ExportError
from bw_legacy.importers.common import cell, decode_text, header_set, read_csv, refuse_known_container, split_list
from bw_legacy.models import IDENTITY, Identity, Item, Vault
from bw_legacy.values import as_prose, humanize
from bw_legacy.vaultbuild import (
    VaultBuilder,
    add_field,
    card_item,
    identity_item,
    login_item,
    note_item,
    split_expiry,
)

_HOW = """\
NordPass exports from the desktop app (Windows, Mac, or Linux) or the web
vault. The browser extension and the phone apps do not export.

  1. Open Settings (the cog, upper left).
  2. Import and Export → Export (some versions say Export items).
  3. Enter your master password and save the .csv file. The name looks like
     NordPass_export.csv or nordpass and the date.

A company admin can turn item exporting off. NordPass does not put one-time
codes in this CSV."""

_LOGIN_TYPES = {"password", "login", "passwords", "creditcard", ""}
_NOTE_TYPES = {"note", "secure_note", "securenote", "secure note"}
_IDENTITY_TYPES = {"identity", "personal_info", "personalinfo", "personal info"}
_CARD_TYPES = {"credit_card", "creditcard", "card", "payment_card", "bank_card"}


def load_nordpass(raw: bytes, label: str) -> Vault:
    refuse_known_container(raw, label)
    text = decode_text(raw, label)
    headers, rows = read_csv(text, label)
    found = header_set(headers)
    markers = {"cardholdername", "cardnumber", "additional_urls", "full_name", "custom_fields", "expirydate"}
    if not {"name", "url", "username", "password"} <= found or not (markers & found):
        raise ExportError(
            f"{label} does not look like a NordPass CSV.\n"
            "The header includes name, url, username, password, and card or folder columns.\n\n" + _HOW
        )
    builder = VaultBuilder("NordPass")
    for row in rows:
        builder.add(_row(builder, row, found))
    if not builder.vault.items:
        raise ExportError(f"{label} has a NordPass header but no items.")
    return builder.vault


def _row(builder: VaultBuilder, row: dict[str, str], found: set[str]) -> Item | None:
    kind = (cell(row, "type") or "").strip().lower().replace(" ", "_")
    name = cell(row, "name") or cell(row, "full_name") or "(no name)"
    folder = builder.folder_id(cell(row, "folder"))
    notes = cell(row, "note")
    urls = []
    if cell(row, "url"):
        urls.append(cell(row, "url") or "")
    urls.extend(split_list(cell(row, "additional_urls")))
    if kind in _CARD_TYPES or (cell(row, "cardnumber") and kind not in _IDENTITY_TYPES | _NOTE_TYPES):
        month, year = split_expiry(cell(row, "expirydate"))
        item = card_item(
            name,
            holder=cell(row, "cardholdername"),
            number=cell(row, "cardnumber"),
            exp_month=month,
            exp_year=year,
            code=cell(row, "cvc"),
            notes=notes,
            folder_id=folder,
        )
        if cell(row, "pin"):
            add_field(item, "PIN", cell(row, "pin"), secret=True, other=True)
        if cell(row, "zipcode"):
            add_field(item, "ZIP code", cell(row, "zipcode"), secret=False, other=True)
    elif kind in _IDENTITY_TYPES or (cell(row, "full_name") and not cell(row, "password") and kind not in _NOTE_TYPES):
        identity = Identity(
            first_name=None,
            last_name=None,
            address1=cell(row, "address1"),
            address2=cell(row, "address2"),
            city=cell(row, "city"),
            state=cell(row, "state"),
            country=cell(row, "country"),
            email=cell(row, "email"),
            phone=cell(row, "phone_number"),
        )
        full = cell(row, "full_name")
        if full:
            parts = full.split()
            identity.first_name = parts[0]
            if len(parts) > 1:
                identity.last_name = " ".join(parts[1:])
        item = identity_item(name, identity, notes=notes, folder_id=folder)
        if not _identity_used(identity) and not notes:
            item = note_item(name, notes, folder_id=folder)
    elif kind in _NOTE_TYPES or (not cell(row, "password") and not cell(row, "username") and notes):
        item = note_item(name, notes, folder_id=folder)
    else:
        item = login_item(
            name,
            username=cell(row, "username") or cell(row, "email"),
            password=cell(row, "password"),
            uris=urls,
            notes=notes,
            folder_id=folder,
        )
        if item.type != IDENTITY and cell(row, "email") and cell(row, "username"):
            add_field(item, "Email", cell(row, "email"), other=True)
    _custom(item, cell(row, "custom_fields"))
    known = {
        "name",
        "url",
        "additional_urls",
        "username",
        "password",
        "note",
        "cardholdername",
        "cardnumber",
        "cvc",
        "pin",
        "expirydate",
        "zipcode",
        "folder",
        "full_name",
        "phone_number",
        "email",
        "address1",
        "address2",
        "city",
        "country",
        "state",
        "type",
        "custom_fields",
        "totp",
    }
    if cell(row, "totp") and item.login is not None and not item.login.totp:
        item.login.totp = as_prose(cell(row, "totp"))
    elif cell(row, "totp"):
        add_field(item, "One-time key", cell(row, "totp"), secret=True, other=True)
    for key, value in row.items():
        if key in known or not value.strip():
            continue
        add_field(item, humanize(key), value, other=True)
    return item


def _identity_used(identity: Identity) -> bool:
    return any(
        (
            identity.first_name,
            identity.last_name,
            identity.address1,
            identity.email,
            identity.phone,
            identity.city,
        )
    )


def _custom(item: Item, raw: str | None) -> None:
    text = as_prose(raw)
    if not text:
        return
    if text.startswith("[") or text.startswith("{"):
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            payload = None
        if isinstance(payload, dict):
            payload = [{"name": key, "value": value} for key, value in payload.items()]
        if isinstance(payload, list):
            for entry in payload:
                if isinstance(entry, dict):
                    label = entry.get("name") or entry.get("label") or "Detail"
                    value = entry.get("value") if "value" in entry else entry.get("content")
                    hidden = str(entry.get("type") or "").lower() in {"hidden", "password", "secret"}
                    add_field(item, str(label), value, secret=hidden or None, other=True)
                elif entry:
                    add_field(item, "Detail", entry, other=True)
            return
    for line in text.splitlines():
        if ":" in line:
            label, value = line.split(":", 1)
            add_field(item, label.strip(), value.strip(), other=True)
        elif line.strip():
            add_field(item, "Detail", line.strip(), other=True)
