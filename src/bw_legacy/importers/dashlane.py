"""Dashlane's ZIP of CSV files, or any one of those CSV files on its own."""

from __future__ import annotations

from pathlib import Path

from bw_legacy.errors import ExportError, refused_encrypted
from bw_legacy.importers.common import (
    DASHLANE_HOW,
    cell,
    decode_text,
    header_set,
    open_zip,
    read_csv,
    refuse_known_container,
)
from bw_legacy.models import Identity, Item, Vault
from bw_legacy.values import as_prose, humanize
from bw_legacy.vaultbuild import (
    VaultBuilder,
    add_field,
    card_item,
    identity_item,
    login_item,
    note_item,
)

_MAPPED_LOGIN = {"title", "note", "username", "password", "url", "otpsecret", "otpurl", "category", "username2", "username3"}


def load_dashlane(raw: bytes, label: str) -> Vault:
    refuse_known_container(raw, label)
    if raw.startswith(b"PK"):
        return _from_zip(raw, label)
    text = decode_text(raw, label).lstrip()
    if text.startswith("{") or text.startswith("["):
        raise ExportError(
            f"{label} looks like JSON, not a Dashlane CSV export.\n\n"
            "Older Dashlane apps could write a JSON file. Export again with "
            "Export to CSV, which is the current unencrypted format.\n\n" + DASHLANE_HOW
        )
    if not text[:1].isprintable() and not text.startswith("\ufeff"):
        raise ExportError(refused_encrypted("Dashlane", DASHLANE_HOW))
    builder = VaultBuilder("Dashlane")
    _consume(builder, text, Path(label).name, label)
    if not builder.vault.items:
        raise ExportError(
            f"{label} does not look like a Dashlane CSV export.\n\n" + DASHLANE_HOW
        )
    return builder.vault


def _from_zip(raw: bytes, label: str) -> Vault:
    archive = open_zip(raw, label, "Dashlane", DASHLANE_HOW)
    builder = VaultBuilder("Dashlane")
    names = [info.filename for info in archive.infolist() if not info.is_dir()]
    csv_names = [name for name in names if name.lower().endswith(".csv")]
    if not csv_names:
        raise ExportError(
            f"{label} is a ZIP but it has no CSV files.\n"
            "A Dashlane secure archive is not this ZIP. Export to CSV instead.\n\n" + DASHLANE_HOW
        )
    for name in csv_names:
        payload = archive.read(name)
        text = decode_text(payload, f"{label} ({name})")
        _consume(builder, text, Path(name).name, f"{label} ({name})")
    if not builder.vault.items:
        raise ExportError(f"{label} did not contain any Dashlane items.")
    return builder.vault


def _consume(builder: VaultBuilder, text: str, filename: str, label: str) -> None:
    headers, rows = read_csv(text, label)
    found = header_set(headers)
    kind = _kind(found, filename)
    if kind is None:
        for row in rows:
            item = note_item(cell(row, "title", "name") or filename, None)
            for key, value in row.items():
                if value.strip():
                    add_field(item, humanize(key), value, other=True)
            builder.add(item)
        return
    for row in rows:
        item = _item(builder, row, kind, found)
        if item is not None:
            builder.add(item)


def _kind(found: set[str], filename: str) -> str | None:
    base = filename.lower()
    if base == "credentials.csv" or {"username", "password", "title"} <= found and (
        {"otpsecret", "otpurl", "username2", "category"} & found
    ):
        return "credentials"
    if "cc_number" in found or ({"type", "account_name"} <= found and {"cc_number", "account_number", "expiration_month"} & found):
        return "payments"
    if "place_of_issue" in found or ({"type", "number"} <= found and "issue_date" in found) or base == "ids.csv":
        return "ids"
    if "item_name" in found or ({"type", "first_name"} <= found and "title" in found) or base == "personalinfo.csv":
        return "personal"
    if base == "securenotes.csv" or (found <= {"title", "note", "notes", "category"} and "title" in found and {"note", "notes"} & found):
        return "notes"
    if {"title", "password", "username"} <= found:
        return "credentials"
    return None


def _item(builder: VaultBuilder, row: dict[str, str], kind: str, found: set[str]) -> Item | None:
    if kind == "credentials":
        return _credentials(builder, row)
    if kind == "payments":
        return _payment(builder, row)
    if kind == "ids":
        return _id_row(builder, row)
    if kind == "personal":
        return _personal_row(builder, row)
    if kind == "notes":
        item = note_item(cell(row, "title"), cell(row, "note", "notes"), folder_id=builder.folder_id(cell(row, "category")))
        for key, value in row.items():
            if key in {"title", "note", "notes", "category"} or not value.strip():
                continue
            add_field(item, humanize(key), value, other=True)
        return item
    return None


def _credentials(builder: VaultBuilder, row: dict[str, str]) -> Item:
    totp = cell(row, "otpurl") or cell(row, "otpsecret")
    item = login_item(
        cell(row, "title"),
        username=cell(row, "username"),
        password=cell(row, "password"),
        uris=[cell(row, "url") or ""],
        totp=totp,
        notes=cell(row, "note"),
        folder_id=builder.folder_id(cell(row, "category")),
    )
    if cell(row, "username2"):
        add_field(item, "Username 2", cell(row, "username2"), other=True)
    if cell(row, "username3"):
        add_field(item, "Username 3", cell(row, "username3"), other=True)
    for key, value in row.items():
        if key in _MAPPED_LOGIN or not value.strip():
            continue
        add_field(item, humanize(key), value, other=True)
    return item


def _payment(builder: VaultBuilder, row: dict[str, str]) -> Item:
    kind = (cell(row, "type") or "").strip().lower()
    folder = builder.folder_id(cell(row, "category") or "Payments")
    if kind in {"bank", "bank_account"}:
        item = note_item(cell(row, "name") or cell(row, "account_name") or "Bank account", cell(row, "note"), folder_id=folder)
        add_field(item, "Account name", cell(row, "account_holder") or cell(row, "account_name"), other=True)
        add_field(item, "Account number", cell(row, "account_number"), secret=True, other=True)
        add_field(item, "Routing number", cell(row, "routing_number"), secret=True, other=True)
        used = {"type", "name", "account_name", "account_holder", "account_number", "routing_number", "note", "category"}
    else:
        name = cell(row, "name") or cell(row, "account_name") or "Card"
        item = card_item(
            name,
            holder=cell(row, "account_name") or cell(row, "account_holder"),
            number=cell(row, "cc_number"),
            exp_month=cell(row, "expiration_month"),
            exp_year=cell(row, "expiration_year"),
            code=cell(row, "code"),
            notes=cell(row, "note"),
            folder_id=folder,
        )
        used = {
            "type",
            "name",
            "account_name",
            "account_holder",
            "cc_number",
            "code",
            "expiration_month",
            "expiration_year",
            "note",
            "category",
        }
    for key, value in row.items():
        if key in used or not value.strip():
            continue
        add_field(item, humanize(key), value, other=True)
    return item


def _id_row(builder: VaultBuilder, row: dict[str, str]) -> Item:
    kind = (cell(row, "type") or "id").strip().lower()
    full = cell(row, "name") or ""
    parts = full.split()
    identity = Identity(
        first_name=parts[0] if parts else None,
        last_name=" ".join(parts[1:]) if len(parts) > 1 else None,
        state=cell(row, "state"),
    )
    title = f"{full} {kind}".strip() or "Identity"
    if kind == "passport":
        identity.passport_number = as_prose(cell(row, "number"))
    elif kind in {"license", "card"}:
        identity.license_number = as_prose(cell(row, "number"))
    elif kind in {"social_security", "ssn"}:
        identity.ssn = as_prose(cell(row, "number"))
    elif kind == "tax_number":
        identity.license_number = as_prose(cell(row, "number"))
        title = full or "Tax number"
    else:
        add_later = cell(row, "number")
        item = identity_item(title, identity, folder_id=builder.folder_id("IDs"))
        add_field(item, "Number", add_later, secret=True, other=True)
        _id_extras(item, row)
        return item
    item = identity_item(title, identity, folder_id=builder.folder_id("IDs"))
    if cell(row, "issue_date"):
        add_field(item, "Issued", cell(row, "issue_date"), secret=False, other=True)
    if cell(row, "expiration_date"):
        add_field(item, "Expires", cell(row, "expiration_date"), secret=False, other=True)
    if cell(row, "place_of_issue"):
        add_field(item, "Place of issue", cell(row, "place_of_issue"), secret=False, other=True)
    _id_extras(item, row)
    return item


def _id_extras(item: Item, row: dict[str, str]) -> None:
    used = {"type", "name", "number", "issue_date", "expiration_date", "place_of_issue", "state"}
    for key, value in row.items():
        if key in used or not value.strip():
            continue
        add_field(item, humanize(key), value, other=True)


def _personal_row(builder: VaultBuilder, row: dict[str, str]) -> Item:
    """One row of personalInfo.csv. Rows are separate so nothing is merged away."""
    kind = (cell(row, "type") or "").strip().lower()
    if kind == "name":
        identity = Identity(
            title=cell(row, "title"),
            first_name=cell(row, "first_name"),
            middle_name=cell(row, "middle_name"),
            last_name=cell(row, "last_name"),
            username=cell(row, "login"),
            email=cell(row, "email"),
            phone=cell(row, "phone_number"),
        )
        full = " ".join(
            part
            for part in (identity.title, identity.first_name, identity.middle_name, identity.last_name)
            if part
        )
        item = identity_item(full or cell(row, "item_name") or "Name", identity, folder_id=builder.folder_id("Personal"))
    elif kind == "address":
        identity = Identity(
            address1=cell(row, "address"),
            city=cell(row, "city"),
            state=cell(row, "state"),
            postal_code=cell(row, "zip"),
            country=cell(row, "country"),
        )
        item = identity_item(cell(row, "item_name") or "Address", identity, folder_id=builder.folder_id("Personal"))
    elif kind == "email":
        identity = Identity(email=cell(row, "email"))
        item = identity_item(cell(row, "item_name") or cell(row, "email") or "Email", identity, folder_id=builder.folder_id("Personal"))
    elif kind in {"number", "phone"}:
        identity = Identity(phone=cell(row, "phone_number"))
        item = identity_item(cell(row, "item_name") or "Phone", identity, folder_id=builder.folder_id("Personal"))
    else:
        item = note_item(cell(row, "item_name") or cell(row, "title") or kind or "Personal info", folder_id=builder.folder_id("Personal"))
    used = {
        "type",
        "title",
        "first_name",
        "middle_name",
        "last_name",
        "login",
        "email",
        "phone_number",
        "address",
        "country",
        "state",
        "city",
        "zip",
        "item_name",
    }
    for key, value in row.items():
        if key in used or not value.strip():
            continue
        add_field(item, humanize(key), value, other=True)
    return item
