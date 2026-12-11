"""Enpass unencrypted JSON export."""

from __future__ import annotations

import json

from bw_legacy.errors import ExportError, refused_encrypted
from bw_legacy.importers.common import ENPASS_HOW, decode_text, refuse_known_container
from bw_legacy.models import Identity, Item, Vault
from bw_legacy.values import as_prose, as_secret, humanize
from bw_legacy.vaultbuild import (
    VaultBuilder,
    add_field,
    card_item,
    identity_item,
    login_item,
    note_item,
    split_expiry,
)

_USER = {"username", "email", "user"}
_PASSWORD = {"password", "pass", "secret"}
_URL = {"url", "website", "uri"}
_TOTP = {"totp", "otp", "one_time_password"}
_CARD_NUM = {"ccnumber", "ccnum", "cardnumber", "number"}
_CARD_CODE = {"cvv", "cvc", "cccvv", "securitycode"}
_CARD_NAME = {"ccname", "cardholder", "ccholder", "nameoncard"}
_CARD_EXP = {"ccexpiry", "expiry", "expiration", "expdate", "expirydate"}


def load_enpass(raw: bytes, label: str) -> Vault:
    refuse_known_container(raw, label)
    text = decode_text(raw, label).lstrip()
    if text[:1] not in "{[":
        raise ExportError(refused_encrypted("Enpass", ENPASS_HOW))
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ExportError(
            f"{label} is not valid Enpass JSON ({exc.msg} on line {exc.lineno}).\n\n" + ENPASS_HOW
        ) from exc
    items = data.get("items") if isinstance(data, dict) else data
    if not isinstance(items, list) or (items and not _looks_enpass(items[0])):
        raise ExportError(
            f"{label} does not look like an Enpass JSON export.\n"
            "Each item should have a title and a list of fields.\n\n" + ENPASS_HOW
        )
    builder = VaultBuilder("Enpass")
    for raw_item in items:
        if isinstance(raw_item, dict):
            builder.add(_item(builder, raw_item))
    if not builder.vault.items:
        raise ExportError(f"{label} has no Enpass items.")
    return builder.vault


def _looks_enpass(item: object) -> bool:
    if not isinstance(item, dict):
        return False
    fields = item.get("fields")
    if isinstance(fields, list) and fields and isinstance(fields[0], dict) and "label" in fields[0]:
        return True
    return "template_type" in item


def _item(builder: VaultBuilder, raw: dict) -> Item | None:
    if raw.get("trashed") in (1, True, "1") or raw.get("deleted") in (1, True, "1"):
        deleted = True
    else:
        deleted = False
    title = as_prose(raw.get("title") or raw.get("name")) or "(no name)"
    notes = as_prose(raw.get("note") or raw.get("notes"))
    folders = raw.get("folders") or raw.get("folders")
    folder_name = None
    if isinstance(folders, list) and folders:
        folder_name = folders[0] if isinstance(folders[0], str) else (folders[0].get("name") if isinstance(folders[0], dict) else None)
    elif isinstance(folders, str):
        folder_name = folders
    folder_id = builder.folder_id(folder_name)
    category = str(raw.get("category") or raw.get("template_type") or "").split(".", 1)[0].lower()
    fields = [field for field in (raw.get("fields") or []) if isinstance(field, dict)]
    username = password = totp = None
    uris: list[str] = []
    card_number = card_code = card_holder = None
    exp_month = exp_year = None
    identity = Identity()
    identity_touched = False
    extras: list[tuple[str, object, bool]] = []
    for field in fields:
        label = str(field.get("label") or field.get("name") or "")
        kind = str(field.get("type") or "").lower()
        value = field.get("value")
        if value in (None, "", [], {}):
            continue
        blob = f"{kind} {label}".casefold()
        if kind in _TOTP or "totp" in blob or "one-time" in blob or "one time" in blob:
            totp = totp or value
            continue
        if kind in _URL or blob.strip() in {"url", "website"}:
            text = as_prose(value)
            if text:
                uris.append(text)
            continue
        if kind in _PASSWORD or label.casefold() == "password":
            password = password or value
            continue
        if kind in _USER or label.casefold() in {"username", "email", "user name"}:
            if category == "identity" and "email" in blob:
                identity.email = as_prose(value)
                identity_touched = True
            else:
                username = username or value
            continue
        if category in {"creditcard", "credit_card", "card", "finance"} or kind in _CARD_NUM | _CARD_CODE | _CARD_NAME | _CARD_EXP:
            if kind in _CARD_NUM or "card number" in blob or label.casefold() in {"number", "card number"}:
                card_number = card_number or value
                continue
            if kind in _CARD_CODE or any(word in blob for word in ("cvv", "cvc", "security code")):
                card_code = card_code or value
                continue
            if kind in _CARD_NAME or "cardholder" in blob or "name on card" in blob:
                card_holder = card_holder or value
                continue
            if kind in _CARD_EXP or "expir" in blob:
                exp_month, exp_year = split_expiry(value)
                continue
        if category == "identity" or kind in {"firstname", "lastname", "phone"}:
            if _take_identity(identity, label, kind, value):
                identity_touched = True
                continue
        sensitive = field.get("sensitive") in (1, True, "1") or kind == "pin"
        extras.append((label or humanize(kind or "Detail"), value, sensitive))
    archived = raw.get("archived") in (1, True, "1")
    if category in {"creditcard", "credit_card", "card"} or card_number:
        item = card_item(
            title,
            holder=card_holder,
            number=card_number,
            exp_month=exp_month,
            exp_year=exp_year,
            code=card_code,
            notes=notes,
            folder_id=folder_id,
            deleted=deleted,
        )
        if password:
            add_field(item, "PIN" if category.startswith("credit") else "Password", password, secret=True, other=True)
    elif category == "identity" or (identity_touched and not password and not username):
        item = identity_item(title, identity, notes=notes, folder_id=folder_id, deleted=deleted)
        if username:
            item.identity.username = as_prose(username) if item.identity else as_prose(username)
    elif category in {"note", "securenote"} and not password and not username:
        item = note_item(title, notes, folder_id=folder_id, deleted=deleted)
    else:
        item = login_item(
            title,
            username=username,
            password=password,
            uris=uris,
            totp=totp,
            notes=notes,
            folder_id=folder_id,
            deleted=deleted,
        )
    if totp and item.login is not None and not item.login.totp:
        item.login.totp = as_prose(totp)
    elif totp and (item.login is None or not item.login.totp):
        add_field(item, "One-time key", totp, secret=True, other=True)
    if archived:
        add_field(item, "Archived", "Yes", secret=False, other=False)
    for label, value, sensitive in extras:
        add_field(item, label, value, secret=True if sensitive else None, other=True)
    tags = raw.get("tags")
    if isinstance(tags, list) and tags:
        add_field(item, "Tags", ", ".join(str(tag) for tag in tags if str(tag).strip()), secret=False, other=False)
    return item


def _take_identity(identity: Identity, label: str, kind: str, value: object) -> bool:
    blob = f"{kind} {label}".casefold()
    text = as_prose(value)
    if text is None:
        return False
    if "first" in blob and "name" in blob:
        identity.first_name = text
    elif "middle" in blob:
        identity.middle_name = text
    elif "last" in blob and "name" in blob:
        identity.last_name = text
    elif blob.strip() in {"email", "e-mail"} or kind == "email":
        identity.email = text
    elif "phone" in blob:
        identity.phone = text
    elif "address" in blob:
        identity.address1 = text
    elif "city" in blob:
        identity.city = text
    elif blob.strip() in {"state", "province"}:
        identity.state = text
    elif "postal" in blob or "zip" in blob:
        identity.postal_code = text
    elif "country" in blob:
        identity.country = text
    elif "company" in blob:
        identity.company = text
    elif "passport" in blob:
        identity.passport_number = as_secret(value)
    elif "licen" in blob:
        identity.license_number = as_secret(value)
    elif "ssn" in blob or "tax" in blob:
        identity.ssn = as_secret(value)
    else:
        return False
    return True
