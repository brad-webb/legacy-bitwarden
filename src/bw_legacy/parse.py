"""Read a Bitwarden JSON or CSV export from a local file.

Encrypted exports are refused. This module does not decrypt anything and
does not contact Bitwarden.
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

from bw_legacy.errors import (
    ACCOUNT_RESTRICTED,
    ENCRYPTED_FIELDS,
    ENCRYPTED_GENERIC,
    PASSWORD_PROTECTED,
    ExportError,
)
from bw_legacy.models import (
    CARD,
    IDENTITY,
    LOGIN,
    NOTE,
    SSH,
    Card,
    Collection,
    CustomField,
    Folder,
    HistoryEntry,
    Identity,
    Item,
    Login,
    SshKey,
    Vault,
)

# Bitwarden ciphertext looks like "2.<iv>|<ciphertext>|<mac>".
_ENC_PREFIX = re.compile(r"^2\.[A-Za-z0-9+/=]{8,}\|[A-Za-z0-9+/=]{8,}")
_TYPE_NAMES = {
    "login": LOGIN,
    "note": NOTE,
    "securenote": NOTE,
    "card": CARD,
    "identity": IDENTITY,
    "sshkey": SSH,
    "ssh": SSH,
}


def load_path(path: Path) -> Vault:
    try:
        raw = path.read_bytes()
    except FileNotFoundError as exc:
        raise ExportError(f"Cannot find {path}.") from exc
    except OSError as exc:
        raise ExportError(f"Cannot read {path}: {exc.strerror or exc}.") from exc
    if not raw.strip():
        raise ExportError(f"{path} is empty.")
    text = _decode(raw, path)
    return load_text(text, label=str(path))


def load_text(text: str, label: str = "export") -> Vault:
    stripped = text.lstrip("\ufeff").lstrip()
    if not stripped:
        raise ExportError(f"{label} is empty.")
    if stripped[0] in "{[":
        return _load_json(stripped, label)
    if _looks_like_csv(stripped):
        return _load_csv(stripped, label)
    if stripped.startswith("2.") or "encKeyValidation" in stripped[:800]:
        raise ExportError(ENCRYPTED_GENERIC)
    raise ExportError(
        f"{label} is not a Bitwarden JSON or CSV export.\n"
        "Export the vault as an unencrypted .json file "
        '(File format ".json", not ".json (Encrypted)").'
    )


def _decode(raw: bytes, path: Path) -> str:
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        try:
            return raw.decode("utf-16")
        except UnicodeError as exc:
            raise ExportError(f"{path} is not valid text.") from exc
    try:
        return raw.decode("utf-8-sig")
    except UnicodeError as exc:
        raise ExportError(
            f"{path} is not a UTF-8 text file. Export again as an unencrypted .json."
        ) from exc


def _looks_like_csv(text: str) -> bool:
    first = text.splitlines()[0].lower() if text.splitlines() else ""
    return "login_password" in first or first.startswith("folder,") or first.startswith("collections,")


def _load_json(text: str, label: str) -> Vault:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ExportError(
            f"{label} is not valid JSON ({exc.msg} on line {exc.lineno}). "
            "Export the vault again as an unencrypted .json file."
        ) from exc
    if isinstance(data, str):
        if data.startswith("2."):
            raise ExportError(ENCRYPTED_GENERIC)
        raise ExportError(f"{label} is not a Bitwarden vault export.")
    if isinstance(data, list):
        items = [_item_from_json(entry) for entry in data if isinstance(entry, dict)]
        _refuse_if_encrypted_items(items)
        return Vault(folders=[], collections=[], items=items, kind="personal")
    if not isinstance(data, dict):
        raise ExportError(f"{label} is not a Bitwarden vault export.")
    _refuse_if_encrypted_document(data)
    folders = _folders(data.get("folders"))
    collections = _collections(data.get("collections"))
    raw_items = data.get("items")
    if raw_items is None:
        raw_items = data.get("ciphers")
    if not isinstance(raw_items, list):
        raise ExportError(
            f"{label} has no list of items. "
            "Use a Bitwarden vault export (.json), not a single locked record."
        )
    items = [_item_from_json(entry) for entry in raw_items if isinstance(entry, dict)]
    _refuse_if_encrypted_items(items)
    kind = "organisation" if collections and not folders else "personal"
    return Vault(folders=folders, collections=collections, items=items, kind=kind)


def _refuse_if_encrypted_document(data: dict) -> None:
    encrypted = data.get("encrypted")
    if encrypted is True or (isinstance(encrypted, str) and encrypted.lower() == "true"):
        protected = data.get("passwordProtected")
        if protected is True or (isinstance(protected, str) and protected.lower() == "true"):
            raise ExportError(PASSWORD_PROTECTED)
        if protected is False or (isinstance(protected, str) and protected.lower() == "false"):
            raise ExportError(ACCOUNT_RESTRICTED)
        raise ExportError(ENCRYPTED_GENERIC)
    blob = data.get("data")
    if isinstance(blob, str) and (blob.startswith("2.") or "encKeyValidation_DO_NOT_EDIT" in data):
        raise ExportError(ENCRYPTED_GENERIC)


def _refuse_if_encrypted_items(items: list[Item]) -> None:
    """Refuse when secret fields are still Bitwarden ciphertext."""
    samples: list[str] = []
    for item in items:
        if item.login and item.login.password:
            samples.append(item.login.password)
        if item.login and item.login.username:
            samples.append(item.login.username)
        if item.notes:
            samples.append(item.notes)
        if len(samples) >= 12:
            break
    if not samples:
        return
    locked = sum(1 for value in samples if _ENC_PREFIX.match(value.strip()))
    if locked >= 1 and locked * 2 >= len(samples):
        raise ExportError(ENCRYPTED_FIELDS)


def _folders(raw: object) -> list[Folder]:
    folders: list[Folder] = []
    if not isinstance(raw, list):
        return folders
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        name = _prose(entry.get("name"))
        if not name:
            continue
        folders.append(Folder(id=str(entry.get("id") or ""), name=name))
    return folders


def _collections(raw: object) -> list[Collection]:
    collections: list[Collection] = []
    if not isinstance(raw, list):
        return collections
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        name = _prose(entry.get("name"))
        if not name:
            continue
        collections.append(Collection(id=str(entry.get("id") or ""), name=name))
    return collections


def _item_from_json(raw: dict) -> Item:
    item_type = _type_value(raw.get("type"))
    login = _login(raw.get("login"))
    card = _card(raw.get("card"))
    identity = _identity(raw.get("identity"))
    ssh_key = _ssh(raw.get("sshKey") or raw.get("sshkey"))
    if item_type not in {LOGIN, NOTE, CARD, IDENTITY, SSH}:
        item_type = _infer_type(login, card, identity, ssh_key)
    deleted = raw.get("deletedDate") not in (None, "")
    return Item(
        name=_prose(raw.get("name")) or "(no name)",
        type=item_type,
        notes=_prose(raw.get("notes")),
        folder_id=_id_or_none(raw.get("folderId")),
        collection_ids=_id_list(raw.get("collectionIds")),
        fields=_fields(raw.get("fields")),
        password_history=_history(raw.get("passwordHistory")),
        login=login,
        card=card,
        identity=identity,
        ssh_key=ssh_key,
        deleted=deleted,
    )


def _infer_type(login: Login | None, card: Card | None, identity: Identity | None, ssh_key: SshKey | None) -> int:
    if ssh_key and (ssh_key.private_key or ssh_key.public_key):
        return SSH
    if card and any((card.number, card.cardholder_name, card.code, card.brand)):
        return CARD
    if identity and any(
        (
            identity.first_name,
            identity.last_name,
            identity.email,
            identity.passport_number,
            identity.license_number,
        )
    ):
        return IDENTITY
    if login and any((login.username, login.password, login.totp, login.uris)):
        return LOGIN
    return NOTE


def _login(raw: object) -> Login | None:
    if not isinstance(raw, dict):
        return None
    uris = _uris(raw.get("uris"))
    passkey_sites = _passkey_sites(raw.get("fido2Credentials"))
    username = _secret(raw.get("username"))
    password = _secret(raw.get("password"))
    for uri in uris:
        lifted_user, lifted_password = _userinfo_from_uri(uri)
        if username is None and lifted_user:
            username = lifted_user
        if password is None and lifted_password:
            password = lifted_password
    totp = _secret(raw.get("totp"))
    if totp is not None:
        totp = totp.strip()
    if not any((username, password, totp, uris, passkey_sites)):
        return None
    return Login(
        username=username,
        password=password,
        totp=totp,
        uris=uris,
        passkey_sites=passkey_sites,
    )


def _userinfo_from_uri(uri: str) -> tuple[str | None, str | None]:
    from bw_legacy.websites import userinfo

    return userinfo(uri)


def _uris(raw: object) -> list[str]:
    if isinstance(raw, str):
        text = _prose(raw)
        return [text] if text else []
    if not isinstance(raw, list):
        return []
    found: list[str] = []
    for entry in raw:
        if isinstance(entry, str):
            text = _prose(entry)
        elif isinstance(entry, dict):
            text = _prose(entry.get("uri"))
        else:
            text = None
        if text:
            found.append(text)
    return found


def _passkey_sites(raw: object) -> list[str]:
    """Record that a passkey exists. The private key is never kept."""
    if not isinstance(raw, list):
        return []
    sites: list[str] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        site = _prose(entry.get("rpId")) or _prose(entry.get("rpName")) or _prose(entry.get("userName"))
        if site and site not in sites:
            sites.append(site)
    return sites


def _card(raw: object) -> Card | None:
    if not isinstance(raw, dict):
        return None
    card = Card(
        cardholder_name=_prose(raw.get("cardholderName")),
        brand=_prose(raw.get("brand")),
        number=_secret(raw.get("number")),
        exp_month=_month(raw.get("expMonth")),
        exp_year=_plain_number(raw.get("expYear")),
        code=_secret(raw.get("code")),
    )
    if not any((card.cardholder_name, card.brand, card.number, card.exp_month, card.exp_year, card.code)):
        return None
    return card


def _identity(raw: object) -> Identity | None:
    if not isinstance(raw, dict):
        return None
    identity = Identity(
        title=_prose(raw.get("title")),
        first_name=_prose(raw.get("firstName")),
        middle_name=_prose(raw.get("middleName")),
        last_name=_prose(raw.get("lastName")),
        address1=_prose(raw.get("address1")),
        address2=_prose(raw.get("address2")),
        address3=_prose(raw.get("address3")),
        city=_prose(raw.get("city")),
        state=_prose(raw.get("state")),
        postal_code=_prose(raw.get("postalCode")),
        country=_prose(raw.get("country")),
        company=_prose(raw.get("company")),
        email=_prose(raw.get("email")),
        phone=_prose(raw.get("phone")),
        ssn=_secret(raw.get("ssn")),
        username=_prose(raw.get("username")),
        passport_number=_secret(raw.get("passportNumber")),
        license_number=_secret(raw.get("licenseNumber")),
    )
    values = (
        identity.title,
        identity.first_name,
        identity.middle_name,
        identity.last_name,
        identity.address1,
        identity.address2,
        identity.address3,
        identity.city,
        identity.state,
        identity.postal_code,
        identity.country,
        identity.company,
        identity.email,
        identity.phone,
        identity.ssn,
        identity.username,
        identity.passport_number,
        identity.license_number,
    )
    if not any(values):
        return None
    return identity


def _ssh(raw: object) -> SshKey | None:
    if not isinstance(raw, dict):
        return None
    key = SshKey(
        private_key=_secret(raw.get("privateKey")),
        public_key=_secret(raw.get("publicKey")),
        fingerprint=_prose(raw.get("keyFingerprint") or raw.get("fingerprint")),
    )
    if not any((key.private_key, key.public_key, key.fingerprint)):
        return None
    return key


def _fields(raw: object) -> list[CustomField]:
    if not isinstance(raw, list):
        return []
    fields: list[CustomField] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        name = _prose(entry.get("name")) or ""
        value = _secret(entry.get("value"))
        linked = entry.get("linkedId")
        try:
            linked_id = int(linked) if linked is not None and linked != "" else None
        except (TypeError, ValueError):
            linked_id = None
        field_type = _type_value(entry.get("type")) if entry.get("type") is not None else 0
        if field_type == 2 and value is not None:
            lowered = value.strip().lower()
            if lowered in {"true", "yes", "1"}:
                value = "Yes"
            elif lowered in {"false", "no", "0"}:
                value = "No"
        fields.append(CustomField(name=name, value=value, type=field_type, linked_id=linked_id))
    return fields


def _history(raw: object) -> list[HistoryEntry]:
    if not isinstance(raw, list):
        return []
    history: list[HistoryEntry] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        password = _secret(entry.get("password"))
        if not password:
            continue
        when = entry.get("lastUsedDate") or entry.get("lastUsed")
        history.append(HistoryEntry(password=password, last_used=_prose(when) if not isinstance(when, str) else when))
    return history


def _load_csv(text: str, label: str) -> Vault:
    try:
        reader = csv.DictReader(io.StringIO(text))
    except csv.Error as exc:
        raise ExportError(f"{label} could not be read as CSV ({exc}).") from exc
    if not reader.fieldnames:
        raise ExportError(f"{label} has no CSV header row.")
    fieldnames = [name.strip() for name in reader.fieldnames if name]
    lowered = {name.lower(): name for name in fieldnames}
    if "login_password" not in lowered and "name" not in lowered:
        raise ExportError(
            f"{label} is not a Bitwarden CSV export. "
            "The header should include login_password, or use a JSON export."
        )
    org = "collections" in lowered
    folders: dict[str, Folder] = {}
    collections: dict[str, Collection] = {}
    items: list[Item] = []
    try:
        rows = list(reader)
    except csv.Error as exc:
        raise ExportError(f"{label} could not be read as CSV ({exc}).") from exc
    for row in rows:
        item = _item_from_csv_row(row, lowered, org, folders, collections)
        if item is not None:
            items.append(item)
    kind = "organisation" if org else "personal"
    return Vault(
        folders=list(folders.values()),
        collections=list(collections.values()),
        items=items,
        kind=kind,
    )


def _cell(row: dict, lowered: dict[str, str], key: str) -> str | None:
    source = lowered.get(key)
    if source is None:
        return None
    return _secret(row.get(source))


def _item_from_csv_row(
    row: dict,
    lowered: dict[str, str],
    org: bool,
    folders: dict[str, Folder],
    collections: dict[str, Collection],
) -> Item | None:
    name = _prose(_cell(row, lowered, "name")) or "(no name)"
    type_name = (_cell(row, lowered, "type") or "login").strip().lower()
    item_type = _TYPE_NAMES.get(type_name, LOGIN)
    notes = _prose(_cell(row, lowered, "notes"))
    folder_name = _prose(_cell(row, lowered, "folder"))
    collection_cell = _prose(_cell(row, lowered, "collections"))
    folder_id = None
    collection_ids: list[str] = []
    if folder_name:
        folder_id = "folder:" + folder_name.casefold()
        folders.setdefault(folder_id, Folder(id=folder_id, name=folder_name))
    if collection_cell:
        for part in re.split(r"[,;]", collection_cell):
            part_name = part.strip()
            if not part_name:
                continue
            cid = "collection:" + part_name.casefold()
            collections.setdefault(cid, Collection(id=cid, name=part_name))
            collection_ids.append(cid)
    uris = _split_csv_uris(_cell(row, lowered, "login_uri") or "")
    login = None
    username = _secret(_cell(row, lowered, "login_username"))
    password = _secret(_cell(row, lowered, "login_password"))
    totp = _secret(_cell(row, lowered, "login_totp"))
    if any((username, password, totp, uris)):
        login = Login(username=username, password=password, totp=totp.strip() if totp else None, uris=uris)
    fields = _fields_from_csv(_cell(row, lowered, "fields") or "")
    if name == "(no name)" and not any((notes, login, fields)):
        return None
    return Item(
        name=name,
        type=item_type,
        notes=notes,
        folder_id=folder_id,
        collection_ids=collection_ids,
        fields=fields,
        login=login,
    )


def _split_csv_uris(cell: str) -> list[str]:
    if not cell.strip():
        return []
    parts = [part.strip() for part in cell.split(",")]
    uris: list[str] = []
    buffer = ""
    for part in parts:
        if not part:
            continue
        looks_like_uri = "://" in part or part.startswith("www.") or ("." in part and " " not in part)
        if buffer and looks_like_uri:
            uris.append(buffer)
            buffer = part
        elif buffer:
            buffer = buffer + "," + part
        else:
            buffer = part
    if buffer:
        uris.append(buffer)
    return uris


def _fields_from_csv(cell: str) -> list[CustomField]:
    if not cell.strip():
        return []
    fields: list[CustomField] = []
    for line in cell.splitlines():
        if not line.strip():
            continue
        if ": " in line:
            name, value = line.split(": ", 1)
        elif ":" in line:
            name, value = line.split(":", 1)
        else:
            name, value = line, ""
        name = name.strip()
        value = value.strip()
        if not name and not value:
            continue
        fields.append(CustomField(name=name, value=value or None, type=0))
    return fields


def _type_value(value: object) -> int:
    if isinstance(value, bool) or value is None:
        return 0
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    text = str(value).strip().lower()
    if text in _TYPE_NAMES:
        return _TYPE_NAMES[text]
    try:
        return int(float(text))
    except ValueError:
        return 0


def _id_or_none(value: object) -> str | None:
    if value is None or value == "":
        return None
    return str(value)


def _id_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if item]
def _prose(value: object) -> str | None:
    text = _secret(value)
    if text is None:
        return None
    text = text.strip()
    return text or None


def _secret(value: object) -> str | None:
    """Keep passwords exactly, including leading or trailing spaces."""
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


def _month(value: object) -> str | None:
    text = _plain_number(value)
    if text and text.isdigit() and len(text) == 1:
        return text.zfill(2)
    return text


def _plain_number(value: object) -> str | None:
    text = _prose(value) if not isinstance(value, (int, float)) else _secret(value)
    return text
