"""Vault objects kept after parsing.

Internal ids, revision dates, and passkey private keys are not stored.
They must not reach the printed document.
"""

from __future__ import annotations

from dataclasses import dataclass, field

LOGIN = 1
NOTE = 2
CARD = 3
IDENTITY = 4
SSH = 5

KIND_LABEL = {
    LOGIN: "Login",
    NOTE: "Note",
    CARD: "Card",
    IDENTITY: "Identity",
    SSH: "SSH key",
}

TYPE_ORDER = {
    LOGIN: 0,
    NOTE: 1,
    CARD: 2,
    IDENTITY: 3,
    SSH: 4,
}


@dataclass
class Folder:
    id: str
    name: str


@dataclass
class Collection:
    id: str
    name: str


@dataclass
class CustomField:
    name: str
    value: str | None
    type: int = 0
    linked_id: int | None = None
    # True when this line did not map onto a standard field. It is printed
    # under "Other details" so the value is not dropped.
    other: bool = False


@dataclass
class HistoryEntry:
    password: str
    last_used: str | None = None


@dataclass
class Login:
    username: str | None = None
    password: str | None = None
    totp: str | None = None
    uris: list[str] = field(default_factory=list)
    passkey_sites: list[str] = field(default_factory=list)


@dataclass
class Card:
    cardholder_name: str | None = None
    brand: str | None = None
    number: str | None = None
    exp_month: str | None = None
    exp_year: str | None = None
    code: str | None = None


@dataclass
class Identity:
    title: str | None = None
    first_name: str | None = None
    middle_name: str | None = None
    last_name: str | None = None
    address1: str | None = None
    address2: str | None = None
    address3: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    company: str | None = None
    email: str | None = None
    phone: str | None = None
    ssn: str | None = None
    username: str | None = None
    passport_number: str | None = None
    license_number: str | None = None


@dataclass
class SshKey:
    private_key: str | None = None
    public_key: str | None = None
    fingerprint: str | None = None


@dataclass
class Item:
    name: str
    type: int
    notes: str | None = None
    folder_id: str | None = None
    collection_ids: list[str] = field(default_factory=list)
    fields: list[CustomField] = field(default_factory=list)
    password_history: list[HistoryEntry] = field(default_factory=list)
    login: Login | None = None
    card: Card | None = None
    identity: Identity | None = None
    ssh_key: SshKey | None = None
    deleted: bool = False
    origin: str = ""


@dataclass
class Vault:
    folders: list[Folder]
    collections: list[Collection]
    items: list[Item]
    kind: str  # "personal" or "organisation"
    sources: list[str] = field(default_factory=lambda: ["Bitwarden"])
    unlock_title: str = ""
    unlock_help: str = ""
