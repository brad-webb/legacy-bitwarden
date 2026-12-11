"""KeePass XML 2.x and KeePassXC / KeePass CSV. .kdbx is refused."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from bw_legacy.errors import ExportError, refused_encrypted
from bw_legacy.importers.common import (
    KEEPASS_HOW,
    cell,
    decode_text,
    header_set,
    is_kdbx,
    read_csv,
    refuse_known_container,
)
from bw_legacy.models import HistoryEntry, Item, Vault
from bw_legacy.values import as_prose, as_secret, humanize
from bw_legacy.vaultbuild import VaultBuilder, add_field, login_item, note_item, ssh_item

_STANDARD = {
    "title",
    "username",
    "password",
    "url",
    "notes",
    "otp",
    "totp",
    "totp seed",
    "timeotp-secret-base32",
    "timeotp-period",
    "timeotp-length",
    "timeotp-algorithm",
}
_SKIP_CSV = {
    "group",
    "title",
    "username",
    "password",
    "url",
    "notes",
    "totp",
    "icon",
    "last modified",
    "created",
    "account",
    "login name",
    "web site",
    "comments",
}


def load_keepass(raw: bytes, label: str) -> Vault:
    refuse_known_container(raw, label)
    if is_kdbx(raw):
        raise ExportError(refused_encrypted("KeePass", KEEPASS_HOW))
    text = decode_text(raw, label).lstrip()
    if text.startswith("<") or "<KeePassFile" in text[:800]:
        return _from_xml(text, label)
    return _from_csv(text, label)


def _from_xml(text: str, label: str) -> Vault:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ExportError(f"{label} is not valid KeePass XML ({exc}).") from exc
    if _local(root.tag) != "KeePassFile":
        raise ExportError(
            f"{label} is not a KeePass XML (2.x) export.\n\n" + KEEPASS_HOW
        )
    database = ""
    for meta in root:
        if _local(meta.tag) != "Meta":
            continue
        for child in meta:
            if _local(child.tag) == "DatabaseName":
                database = (child.text or "").strip()
    builder = VaultBuilder("KeePass")
    for child in root:
        if _local(child.tag) == "Root":
            for group in child:
                if _local(group.tag) == "Group":
                    _walk_group(builder, group, "", database, deleted=False)
    if not builder.vault.items:
        raise ExportError(f"{label} is KeePass XML but it has no entries.")
    return builder.vault


def _walk_group(builder: VaultBuilder, group: ET.Element, parent: str, database: str, deleted: bool) -> None:
    name = ""
    for child in group:
        if _local(child.tag) == "Name":
            name = (child.text or "").strip()
            break
    in_bin = deleted or name.casefold() in {"recycle bin", "trash", "bin"}
    if name.casefold() in {"root", "database"} or (database and name == database):
        path = parent
    elif parent and name:
        path = f"{parent} / {name}"
    else:
        path = name or parent
    for child in group:
        tag = _local(child.tag)
        if tag == "Entry":
            builder.add(_entry(builder, child, path, in_bin))
        elif tag == "Group":
            _walk_group(builder, child, path, database, in_bin)


def _entry(builder: VaultBuilder, entry: ET.Element, folder: str, deleted: bool) -> Item:
    strings: list[tuple[str, str]] = []
    history: list[HistoryEntry] = []
    tags = ""
    for child in entry:
        tag = _local(child.tag)
        if tag == "String":
            strings.append(_string(child))
        elif tag == "Tags":
            tags = (child.text or "").strip()
        elif tag == "History":
            history.extend(_history(child))
    values = {key.casefold(): value for key, value in strings if key}
    title = as_prose(values.get("title")) or "(no name)"
    username = values.get("username")
    password = values.get("password")
    url = as_prose(values.get("url"))
    notes = as_prose(values.get("notes"))
    totp = as_prose(values.get("otp") or values.get("totp") or values.get("timeotp-secret-base32") or values.get("totp seed"))
    folder_id = builder.folder_id(folder)
    private = values.get("private key") or values.get("privatekey")
    public = values.get("public key") or values.get("publickey")
    if private or public or "begin openssh private key" in (private or "").lower() or "begin openssh private key" in (password or "").lower():
        if not private and password and "PRIVATE KEY" in password:
            private = password
            password = None
        item = ssh_item(
            title,
            private_key=private,
            public_key=public,
            fingerprint=values.get("fingerprint"),
            notes=notes,
            folder_id=folder_id,
            deleted=deleted,
        )
        if password:
            add_field(item, "Password", password, secret=True, other=False)
    else:
        item = login_item(
            title,
            username=username,
            password=password,
            uris=[url] if url else [],
            totp=totp,
            notes=notes,
            folder_id=folder_id,
            history=history,
            deleted=deleted,
        )
        if item.login is None and notes:
            item = note_item(title, notes, folder_id=folder_id, deleted=deleted)
    if tags:
        add_field(item, "Tags", tags.replace(";", ", "), secret=False, other=False)
    for key, value in strings:
        if not key or key.casefold() in _STANDARD or not as_prose(value) and not as_secret(value):
            continue
        if key.casefold() in {"private key", "public key", "privatekey", "publickey", "fingerprint"}:
            continue
        add_field(item, key, value, other=True)
    return item


def _string(node: ET.Element) -> tuple[str, str]:
    key = ""
    value = ""
    for child in node:
        if _local(child.tag) == "Key":
            key = child.text or ""
        elif _local(child.tag) == "Value":
            value = child.text or ""
    return key, value


def _history(node: ET.Element) -> list[HistoryEntry]:
    found: list[HistoryEntry] = []
    for entry in node:
        if _local(entry.tag) != "Entry":
            continue
        password = ""
        when = ""
        for child in entry:
            if _local(child.tag) == "String":
                key, value = _string(child)
                if key.casefold() == "password" and value:
                    password = value
            elif _local(child.tag) == "Times":
                for part in child:
                    if _local(part.tag) in {"LastModificationTime", "LastAccessTime"} and part.text:
                        when = part.text
                        break
        if password:
            found.append(HistoryEntry(password=password, last_used=when or None))
    return found


def _from_csv(text: str, label: str) -> Vault:
    headers, rows = read_csv(text, label)
    found = header_set(headers)
    keepassxc = {"group", "title", "username", "password", "url"} <= found
    keepass2 = {"account", "login name", "password"} <= found and {"web site", "comments"} & found
    if not keepassxc and not keepass2:
        raise ExportError(
            f"{label} does not look like a KeePass or KeePassXC CSV.\n\n" + KEEPASS_HOW
        )
    builder = VaultBuilder("KeePass")
    for row in rows:
        if keepassxc:
            item = login_item(
                cell(row, "title"),
                username=cell(row, "username"),
                password=cell(row, "password"),
                uris=[cell(row, "url") or ""],
                totp=cell(row, "totp"),
                notes=cell(row, "notes"),
                folder_id=builder.folder_id(cell(row, "group")),
            )
        else:
            item = login_item(
                cell(row, "account"),
                username=cell(row, "login name"),
                password=cell(row, "password"),
                uris=[cell(row, "web site") or ""],
                notes=cell(row, "comments"),
                folder_id=builder.folder_id(cell(row, "group")),
            )
        for key, value in row.items():
            if key in _SKIP_CSV or not value.strip():
                continue
            add_field(item, humanize(key), value, other=True)
        builder.add(item)
    if not builder.vault.items:
        raise ExportError(f"{label} has a KeePass header but no entries.")
    return builder.vault


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]
