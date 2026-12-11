"""Build vault items without repeating folder bookkeeping."""

from __future__ import annotations

import re

from bw_legacy.models import (
    CARD,
    IDENTITY,
    LOGIN,
    NOTE,
    SSH,
    Card,
    CustomField,
    Folder,
    HistoryEntry,
    Identity,
    Item,
    Login,
    SshKey,
    Vault,
)
from bw_legacy.sources import unlock_for
from bw_legacy.values import as_prose, as_secret

_SECRET_WORDS = (
    "password",
    "passcode",
    "secret",
    "pin",
    "cvv",
    "cvc",
    "security code",
    "account number",
    "card number",
    "routing",
    "ssn",
    "social security",
    "passport",
    "licence",
    "license",
    "recovery code",
    "backup code",
)


def is_secret_label(name: str) -> bool:
    lowered = name.casefold()
    return any(word in lowered for word in _SECRET_WORDS)


class VaultBuilder:
    def __init__(self, source: str):
        title, help_text = unlock_for([source])
        self.source = source
        self.vault = Vault(
            folders=[],
            collections=[],
            items=[],
            kind="personal",
            sources=[source],
            unlock_title=title,
            unlock_help=help_text,
        )
        self._folders: dict[str, str] = {}

    def folder_id(self, name: str | None) -> str | None:
        text = as_prose(name)
        if not text:
            return None
        parts = [part.strip() for part in re.split(r"[\\/]+", text) if part.strip()]
        if not parts:
            return None
        cleaned = " / ".join(parts)
        if cleaned.casefold() in {"none", "(none)", "no folder", "unassigned"}:
            return None
        key = cleaned.casefold()
        existing = self._folders.get(key)
        if existing:
            return existing
        folder_id = "folder:" + key
        self._folders[key] = folder_id
        self.vault.folders.append(Folder(id=folder_id, name=cleaned))
        return folder_id

    def add(self, item: Item | None) -> None:
        if item is None or _blank(item):
            return
        if not item.origin:
            item.origin = self.source
        self.vault.items.append(item)


def add_field(
    item: Item,
    name: str | None,
    value: object,
    *,
    secret: bool | None = None,
    other: bool = True,
) -> None:
    label = as_prose(name) or "Detail"
    if secret is None:
        secret = is_secret_label(label)
    text = as_secret(value) if secret else as_prose(value)
    if text is None:
        return
    item.fields.append(CustomField(name=label, value=text, type=1 if secret else 0, other=other))


def login_item(
    name: str | None,
    *,
    username: object = None,
    password: object = None,
    uris: list[str] | None = None,
    totp: object = None,
    notes: object = None,
    folder_id: str | None = None,
    passkey_sites: list[str] | None = None,
    history: list[HistoryEntry] | None = None,
    deleted: bool = False,
) -> Item:
    user = as_prose(username)
    secret = as_secret(password)
    code = as_prose(totp)
    sites = [site for site in (passkey_sites or []) if site]
    addresses = []
    for uri in uris or []:
        text = as_prose(uri)
        if text and text not in addresses:
            addresses.append(text)
    login = None
    if any((user, secret, code, addresses, sites)):
        login = Login(
            username=user,
            password=secret,
            totp=code,
            uris=addresses,
            passkey_sites=sites,
        )
    return Item(
        name=as_prose(name) or "(no name)",
        type=LOGIN if login is not None else NOTE,
        notes=as_prose(notes),
        folder_id=folder_id,
        password_history=list(history or []),
        login=login,
        deleted=deleted,
    )


def note_item(
    name: str | None,
    notes: object = None,
    *,
    folder_id: str | None = None,
    deleted: bool = False,
) -> Item:
    return Item(
        name=as_prose(name) or "(no name)",
        type=NOTE,
        notes=as_prose(notes),
        folder_id=folder_id,
        deleted=deleted,
    )


def card_item(
    name: str | None,
    *,
    holder: object = None,
    brand: object = None,
    number: object = None,
    exp_month: object = None,
    exp_year: object = None,
    code: object = None,
    notes: object = None,
    folder_id: str | None = None,
    deleted: bool = False,
) -> Item:
    month = as_prose(exp_month)
    if month and month.isdigit() and len(month) == 1:
        month = month.zfill(2)
    card = Card(
        cardholder_name=as_prose(holder),
        brand=as_prose(brand),
        number=as_secret(number),
        exp_month=month,
        exp_year=as_prose(exp_year),
        code=as_secret(code),
    )
    if not any((card.cardholder_name, card.brand, card.number, card.exp_month, card.exp_year, card.code)):
        return note_item(name, notes, folder_id=folder_id, deleted=deleted)
    return Item(
        name=as_prose(name) or card.cardholder_name or "(no name)",
        type=CARD,
        notes=as_prose(notes),
        folder_id=folder_id,
        card=card,
        deleted=deleted,
    )


def identity_item(
    name: str | None,
    identity: Identity,
    *,
    notes: object = None,
    folder_id: str | None = None,
    deleted: bool = False,
) -> Item:
    return Item(
        name=as_prose(name) or "(no name)",
        type=IDENTITY,
        notes=as_prose(notes),
        folder_id=folder_id,
        identity=identity,
        deleted=deleted,
    )


def ssh_item(
    name: str | None,
    *,
    private_key: object = None,
    public_key: object = None,
    fingerprint: object = None,
    notes: object = None,
    folder_id: str | None = None,
    deleted: bool = False,
) -> Item:
    key = SshKey(
        private_key=as_secret(private_key),
        public_key=as_secret(public_key),
        fingerprint=as_prose(fingerprint),
    )
    return Item(
        name=as_prose(name) or "(no name)",
        type=SSH,
        notes=as_prose(notes),
        folder_id=folder_id,
        ssh_key=key,
        deleted=deleted,
    )


def split_expiry(value: object) -> tuple[str | None, str | None]:
    text = as_prose(value)
    if not text:
        return None, None
    if "/" in text:
        left, right = text.split("/", 1)
        return _month(left), as_prose(right)
    if "-" in text and text[:4].isdigit():
        year, rest = text.split("-", 1)
        month = rest.split("-", 1)[0]
        return _month(month), as_prose(year)
    if text.isdigit() and len(text) == 4:
        return text[:2], "20" + text[2:]
    if text.isdigit() and len(text) == 6:
        return text[4:6], text[:4]
    return text, None


def _month(value: str) -> str | None:
    text = value.strip()
    if text.isdigit() and len(text) == 1:
        return text.zfill(2)
    return text or None


def _blank(item: Item) -> bool:
    if item.name not in {"", "(no name)"}:
        return False
    if item.notes or item.fields or item.password_history:
        return False
    if item.login and any(
        (item.login.username, item.login.password, item.login.totp, item.login.uris, item.login.passkey_sites)
    ):
        return False
    if item.card and any(
        (item.card.cardholder_name, item.card.brand, item.card.number, item.card.exp_month, item.card.exp_year, item.card.code)
    ):
        return False
    if item.identity is not None:
        return False
    if item.ssh_key and any((item.ssh_key.private_key, item.ssh_key.public_key, item.ssh_key.fingerprint)):
        return False
    return True
