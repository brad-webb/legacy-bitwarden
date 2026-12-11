"""Keeper JSON and CSV. The encrypted KeePass export is refused."""

from __future__ import annotations

import json

from bw_legacy.errors import ExportError, refused_encrypted
from bw_legacy.importers.common import (
    KEEPER_HOW,
    cell,
    decode_text,
    header_set,
    is_kdbx,
    read_csv,
    refuse_known_container,
)
from bw_legacy.models import IDENTITY, Identity, Item, Vault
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

_CARD_TYPES = {"bankcard", "bank_card", "paymentcard", "card"}
_NOTE_TYPES = {"encryptednotes", "note", "general", "photo", "file", "encrypted_notes"}
_IDENTITY_TYPES = {
    "address",
    "contact",
    "birthcertificate",
    "driverlicense",
    "driverslicense",
    "passport",
    "healthinsurance",
    "ssncard",
    "membership",
}
_SSH_TYPES = {"sshkeys", "sshkey"}
_SKIP_KEYS = {
    "record_uid",
    "uid",
    "$id",
    "revision",
    "client_modified_time",
    "schema",
    "folders",
    "custom_fields",
    "title",
    "name",
    "notes",
    "login",
    "password",
    "login_url",
    "url",
    "$type",
    "type",
}


def load_keeper(raw: bytes, label: str) -> Vault:
    refuse_known_container(raw, label)
    if is_kdbx(raw):
        raise ExportError(refused_encrypted("Keeper", KEEPER_HOW))
    text = decode_text(raw, label).lstrip()
    if text[:1] in "{[":
        return _from_json(text, label)
    return _from_csv(text, label)


def _from_json(text: str, label: str) -> Vault:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ExportError(f"{label} is not valid JSON ({exc.msg} on line {exc.lineno}).") from exc
    if isinstance(data, dict) and (
        data.get("encrypted") is True or isinstance(data.get("records"), str)
    ):
        raise ExportError(refused_encrypted("Keeper", KEEPER_HOW))
    records = data.get("records") if isinstance(data, dict) else data
    if not isinstance(records, list):
        raise ExportError(
            f"{label} does not look like a Keeper JSON export.\n"
            "It should contain a list of records.\n\n" + KEEPER_HOW
        )
    builder = VaultBuilder("Keeper")
    for record in records:
        if isinstance(record, dict):
            builder.add(_record(builder, record))
    if not builder.vault.items:
        raise ExportError(f"{label} has no Keeper records.")
    return builder.vault


def _record(builder: VaultBuilder, record: dict) -> Item:
    kind = str(record.get("$type") or record.get("type") or "login").replace(" ", "")
    kind_key = kind.lower()
    title = as_prose(record.get("title") or record.get("name")) or "(no name)"
    notes = as_prose(record.get("notes"))
    folder = _folder(builder, record.get("folders"))
    username = as_prose(record.get("login") or record.get("username"))
    password = as_secret(record.get("password"))
    url = as_prose(record.get("login_url") or record.get("url"))
    custom = record.get("custom_fields")
    totp = _totp_from(record, custom)
    if kind_key in _SSH_TYPES or record.get("privateKey") or record.get("private_key"):
        item = _ssh(title, record, notes, folder)
    elif kind_key in _CARD_TYPES or record.get("cardNumber") or record.get("paymentCard"):
        item = _card(title, record, notes, folder)
    elif kind_key in _IDENTITY_TYPES:
        item = _identity(title, record, notes, folder, kind_key)
    elif kind_key in _NOTE_TYPES and not password and not username:
        item = note_item(title, notes, folder_id=folder)
    else:
        item = login_item(
            title,
            username=username,
            password=password,
            uris=[url] if url else [],
            totp=totp,
            notes=notes,
            folder_id=folder,
        )
        totp = None
    if totp and (item.login is None or not item.login.totp):
        if item.login is not None:
            item.login.totp = totp
        else:
            add_field(item, "One-time key", totp, secret=True, other=True)
    _add_custom(item, custom)
    _add_leftover(item, record)
    return item


def _folder(builder: VaultBuilder, raw: object) -> str | None:
    if isinstance(raw, str):
        return builder.folder_id(raw)
    if isinstance(raw, list) and raw:
        first = raw[0]
        if isinstance(first, str):
            return builder.folder_id(first)
        if isinstance(first, dict):
            shared = as_prose(first.get("shared_folder"))
            private = as_prose(first.get("folder"))
            if shared and private:
                return builder.folder_id(f"{shared}/{private}")
            return builder.folder_id(private or shared)
    return None


def _totp_from(record: dict, custom: object) -> str | None:
    for key in ("totp", "oneTimeCode", "$oneTimeCode"):
        text = as_prose(record.get(key))
        if text:
            return text
    if isinstance(custom, dict):
        for key in ("$oneTimeCode", "oneTimeCode", "totp", "TFC:Seed"):
            text = as_prose(custom.get(key))
            if text:
                return text
    return None


def _ssh(title: str, record: dict, notes: str | None, folder: str | None) -> Item:
    from bw_legacy.vaultbuild import ssh_item

    key = record.get("sshKey") if isinstance(record.get("sshKey"), dict) else record
    item = ssh_item(
        title,
        private_key=key.get("privateKey") or key.get("private_key"),
        public_key=key.get("publicKey") or key.get("public_key"),
        fingerprint=key.get("fingerprint") or key.get("keyFingerprint"),
        notes=notes,
        folder_id=folder,
    )
    password = as_secret(record.get("password"))
    if password:
        add_field(item, "Password", password, secret=True, other=False)
    return item


def _card(title: str, record: dict, notes: str | None, folder: str | None) -> Item:
    nested = record.get("paymentCard") if isinstance(record.get("paymentCard"), dict) else {}
    number = record.get("cardNumber") or nested.get("cardNumber") or record.get("number")
    expiry = record.get("cardExpirationDate") or nested.get("cardExpirationDate") or record.get("expiration")
    month, year = split_expiry(expiry)
    code = record.get("cardSecurityCode") or nested.get("cardSecurityCode") or record.get("cvv")
    holder = record.get("cardholderName") or nested.get("cardholderName") or record.get("nameOnCard")
    return card_item(
        title,
        holder=holder,
        brand=record.get("cardBrand") or record.get("brand"),
        number=number,
        exp_month=month,
        exp_year=year,
        code=code,
        notes=notes,
        folder_id=folder,
    )


def _identity(title: str, record: dict, notes: str | None, folder: str | None, kind_key: str) -> Item:
    identity = Identity(
        first_name=as_prose(record.get("firstName") or record.get("first_name")),
        middle_name=as_prose(record.get("middleName") or record.get("middle_name")),
        last_name=as_prose(record.get("lastName") or record.get("last_name")),
        address1=as_prose(record.get("address1") or record.get("street1") or record.get("address")),
        address2=as_prose(record.get("address2") or record.get("street2")),
        city=as_prose(record.get("city")),
        state=as_prose(record.get("state") or record.get("stateProvince")),
        postal_code=as_prose(record.get("zip") or record.get("postalCode")),
        country=as_prose(record.get("country")),
        email=as_prose(record.get("email")),
        phone=as_prose(record.get("phone") or record.get("phoneNumber")),
        company=as_prose(record.get("company")),
        ssn=as_secret(record.get("ssn") or record.get("identityNumber") if kind_key == "ssncard" else record.get("ssn")),
        passport_number=as_secret(record.get("passportNumber") or (record.get("number") if kind_key == "passport" else None)),
        license_number=as_secret(
            record.get("licenseNumber") or (record.get("number") if "license" in kind_key else None)
        ),
    )
    full = record.get("fullName")
    if full and not identity.first_name:
        parts = str(full).split()
        identity.first_name = parts[0]
        if len(parts) > 1:
            identity.last_name = " ".join(parts[1:])
    return identity_item(title, identity, notes=notes, folder_id=folder)


def _add_custom(item: Item, custom: object) -> None:
    if isinstance(custom, dict):
        pairs = custom.items()
    elif isinstance(custom, list):
        pairs = []
        for entry in custom:
            if isinstance(entry, dict):
                pairs.append((entry.get("name") or entry.get("label") or "Detail", entry.get("value")))
            elif isinstance(entry, str) and ":" in entry:
                label, value = entry.split(":", 1)
                pairs.append((label, value))
        pairs = list(pairs)
    elif isinstance(custom, str) and custom.strip():
        for line in custom.splitlines():
            if ":" in line:
                label, value = line.split(":", 1)
                add_field(item, label.strip(), value.strip(), other=True)
            elif line.strip():
                add_field(item, "Detail", line.strip(), other=True)
        return
    else:
        return
    for key, value in pairs:
        label = str(key)
        if label.lstrip("$").lower() in {"onetimecode", "totp", "tfc:seed"}:
            continue
        add_field(item, humanize(label.lstrip("$")), value, other=True)


def _add_leftover(item: Item, record: dict) -> None:
    for key, value in record.items():
        if key in _SKIP_KEYS or key.startswith("$"):
            continue
        if isinstance(value, (dict, list)) or value in (None, ""):
            continue
        label = humanize(key)
        if any(field.name == label and field.value == as_prose(value) for field in item.fields):
            continue
        if item.login and as_prose(value) in {item.login.username, item.login.password, item.login.totp}:
            continue
        add_field(item, label, value, other=True)


def _from_csv(text: str, label: str) -> Vault:
    headers, rows = read_csv(text, label)
    found = header_set(headers)
    if not {"title", "login", "password"} <= found or not ({"login_url", "website address"} & found):
        raise ExportError(
            f"{label} does not look like a Keeper CSV export.\n"
            "The header is Folder, Title, Login, Password, Website Address, Notes, "
            "Shared Folder, Custom Fields.\n\n" + KEEPER_HOW
        )
    builder = VaultBuilder("Keeper")
    known = {"folder", "title", "login", "password", "website address", "login_url", "notes", "shared folder", "custom fields", "custom_fields"}
    for row in rows:
        folder_name = cell(row, "folder")
        shared = cell(row, "shared folder")
        if shared and folder_name:
            folder = builder.folder_id(f"{shared}/{folder_name}")
        else:
            folder = builder.folder_id(folder_name or shared)
        item = login_item(
            cell(row, "title"),
            username=cell(row, "login"),
            password=cell(row, "password"),
            uris=[cell(row, "website address", "login_url") or ""],
            notes=cell(row, "notes"),
            folder_id=folder,
        )
        _add_custom(item, cell(row, "custom fields", "custom_fields"))
        for key, value in row.items():
            if key in known or not value.strip():
                continue
            add_field(item, humanize(key), value, other=True)
        builder.add(item)
    if not builder.vault.items:
        raise ExportError(f"{label} has a Keeper header but no records.")
    return builder.vault
