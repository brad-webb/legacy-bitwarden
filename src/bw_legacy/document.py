"""Turn a parsed vault into the lines that will actually be printed.

Empty fields are omitted here, so the PDF and the HTML cannot show them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from fnmatch import fnmatch

from bw_legacy.models import (
    CARD,
    IDENTITY,
    LOGIN,
    NOTE,
    SSH,
    KIND_LABEL,
    Item,
    Vault,
)
from bw_legacy.secrets import is_grouped, lookalike_hint
from bw_legacy.sources import phrase, unlock_for
from bw_legacy.totp import TotpInfo, parse_totp
from bw_legacy.websites import split_websites

UNFILED = "Not in a folder"
UNCOLLECTED = "Not in a collection"

_SECRET_NAMES = (
    "pin",
    "password",
    "passcode",
    "secret",
    "cvv",
    "cvc",
    "security code",
    "account number",
    "member number",
    "card number",
)


@dataclass
class Options:
    include_folders: list[str] = field(default_factory=list)
    exclude_folders: list[str] = field(default_factory=list)
    exclude_names: list[str] = field(default_factory=list)
    show_totp: bool = True
    show_notes: bool = True
    show_history: bool = False
    show_qr: bool = True
    group_by: str = "folder"
    sort: str = "name"
    owner: str = ""
    prepared: date | None = None
    paper: str = "a4"
    sample_banner: bool = False


@dataclass
class DisplayRow:
    label: str
    value: str
    style: str
    totp: TotpInfo | None = None


@dataclass
class Entry:
    anchor: str
    name: str
    kind: str
    kind_label: str
    group: str
    domain: str
    path: str
    also_domains: list[str]
    rows: list[DisplayRow]


@dataclass
class Group:
    name: str
    anchor: str
    entries: list[Entry]


@dataclass
class LegacyDocument:
    owner: str
    prepared: date
    prepared_display: str
    paper: str
    sample_banner: bool
    show_qr: bool
    groups: list[Group]
    omitted_count: int
    filtered: bool
    source_label: str
    sources: list[str]
    unlock_title: str
    unlock_help: str
    warnings: list[str]

    @property
    def entries(self) -> list[Entry]:
        found: list[Entry] = []
        for group in self.groups:
            found.extend(group.entries)
        return found

    @property
    def item_count(self) -> int:
        return len(self.entries)

    def counts_by_kind(self) -> list[tuple[str, int]]:
        order = ["login", "note", "card", "identity", "ssh"]
        singular = {
            "login": "login",
            "note": "note",
            "card": "card",
            "identity": "identity",
            "ssh": "SSH key",
        }
        plural = {
            "login": "logins",
            "note": "notes",
            "card": "cards",
            "identity": "identities",
            "ssh": "SSH keys",
        }
        totals = {key: 0 for key in order}
        for entry in self.entries:
            totals[entry.kind] = totals.get(entry.kind, 0) + 1
        rendered: list[tuple[str, int]] = []
        for key in order:
            count = totals.get(key, 0)
            if not count:
                continue
            word = singular[key] if count == 1 else plural[key]
            rendered.append((word, count))
        return rendered


def build_document(vault: Vault, options: Options | None = None) -> LegacyDocument:
    options = options or Options()
    prepared = options.prepared or date.today()
    kept: list[tuple[Item, list[str]]] = []
    omitted = 0
    active = [item for item in vault.items if not item.deleted]
    for item in active:
        names = _group_names(item, vault)
        if not _kept(item, names, options):
            omitted += 1
            continue
        kept.append((item, names))
    warnings = _unknown_folder_warnings(vault, options)
    grouped: dict[str, list[Entry]] = {}
    order: list[str] = []
    for index, (item, names) in enumerate(kept):
        group_name, extras = _display_group(item, names, options)
        source_name = item.origin or (vault.sources[0] if vault.sources else "the password manager")
        entry = _entry(item, group_name, extras, options, index, source_name)
        if group_name not in grouped:
            grouped[group_name] = []
            order.append(group_name)
        grouped[group_name].append(entry)
    for entries in grouped.values():
        entries.sort(key=lambda entry: _entry_sort_key(entry, options.sort))
    order.sort(key=_group_sort_key)
    groups = [
        Group(name=name, anchor=f"g{index:03d}", entries=grouped[name])
        for index, name in enumerate(order)
    ]
    sources = list(vault.sources) or ["Bitwarden"]
    if sources == ["Bitwarden"] and vault.kind == "organisation":
        source = "Bitwarden (an organisation vault)"
    else:
        source = phrase(sources)
    unlock_title = vault.unlock_title
    unlock_help = vault.unlock_help
    if not unlock_help:
        unlock_title, unlock_help = unlock_for(sources)
    elif not unlock_title:
        unlock_title = unlock_for(sources)[0]
    return LegacyDocument(
        owner=options.owner.strip(),
        prepared=prepared,
        prepared_display=human_date(prepared),
        paper=options.paper,
        sample_banner=options.sample_banner,
        show_qr=options.show_qr,
        groups=groups,
        omitted_count=omitted,
        filtered=bool(options.include_folders or options.exclude_folders or options.exclude_names),
        source_label=source,
        sources=sources,
        unlock_title=unlock_title,
        unlock_help=unlock_help,
        warnings=warnings,
    )


def human_date(value: date) -> str:
    return f"{value.day} {value.strftime('%B')} {value.year}"


def _entry(
    item: Item,
    group_name: str,
    extras: list[str],
    options: Options,
    index: int,
    source_name: str,
) -> Entry:
    domain, path, also = ("", "", [])
    if item.login and item.login.uris:
        domain, path, also = split_websites(item.login.uris)
    rows = _rows(item, options, domain, source_name)
    if extras:
        rows.append(DisplayRow("Also filed under", ", ".join(extras), "text"))
    kind = {LOGIN: "login", NOTE: "note", CARD: "card", IDENTITY: "identity", SSH: "ssh"}.get(
        item.type, "note"
    )
    return Entry(
        anchor=f"e{index:04d}",
        name=item.name,
        kind=kind,
        kind_label=KIND_LABEL.get(item.type, "Item"),
        group=group_name,
        domain=domain,
        path=path,
        also_domains=also,
        rows=rows,
    )


def _rows(item: Item, options: Options, domain: str, source_name: str) -> list[DisplayRow]:
    if item.type == CARD and item.card:
        rows = _card_rows(item)
    elif item.type == IDENTITY and item.identity:
        rows = _identity_rows(item)
    elif item.type == SSH and item.ssh_key:
        rows = _ssh_rows(item)
    else:
        rows = _login_rows(item, options, domain, source_name)
    normal, others = _custom_rows(item)
    rows.extend(normal)
    if options.show_history:
        rows.extend(_history_rows(item))
    if options.show_notes and item.notes:
        rows.append(DisplayRow("Notes", item.notes, "note"))
    if others:
        rows.append(DisplayRow("Other details", "", "section"))
        rows.extend(others)
    rows = [row for row in rows if row.value or row.style == "section"]
    if not rows:
        rows.append(DisplayRow("", "Nothing was saved for this item.", "blurb"))
    return rows


def _login_rows(item: Item, options: Options, domain: str, source_name: str) -> list[DisplayRow]:
    rows: list[DisplayRow] = []
    login = item.login
    if login and login.username:
        rows.append(DisplayRow("Username", login.username, "text"))
    if login and login.password:
        rows.append(DisplayRow("Password", login.password, "secret"))
        hint = lookalike_hint(login.password)
        if hint:
            rows.append(DisplayRow("", hint, "hint"))
    if options.show_totp and login and login.totp:
        info = parse_totp(login.totp, item.name, domain)
        if info and info.secret:
            rows.append(DisplayRow("One-time key", info.secret, "totp", totp=info))
    if login and login.passkey_sites:
        sites = ", ".join(login.passkey_sites)
        if login.password:
            text = (
                f"A passkey is also saved for {sites}. A passkey cannot be typed. "
                "Use the username and password above. A technical person can import "
                "the original vault if the site insists on the passkey."
            )
        else:
            text = (
                f"This account uses a passkey for {sites}. A passkey cannot be typed, "
                "and no password was saved. A technical person would need the original "
                f"{source_name} export."
            )
        rows.append(DisplayRow("Passkey", text, "blurb"))
    return rows


def _card_rows(item: Item) -> list[DisplayRow]:
    card = item.card
    assert card is not None
    rows: list[DisplayRow] = []
    if card.cardholder_name and card.cardholder_name.casefold() != item.name.casefold():
        rows.append(DisplayRow("Name on card", card.cardholder_name, "text"))
    if card.brand:
        rows.append(DisplayRow("Card type", card.brand, "text"))
    if card.number:
        rows.append(DisplayRow("Card number", card.number, "secret"))
    expiry = _expiry(card.exp_month, card.exp_year)
    if expiry:
        rows.append(DisplayRow("Expires", expiry, "text"))
    if card.code:
        rows.append(DisplayRow("Security code", card.code, "secret"))
    return rows


def _identity_rows(item: Item) -> list[DisplayRow]:
    identity = item.identity
    assert identity is not None
    rows: list[DisplayRow] = []
    full = " ".join(
        part
        for part in (identity.title, identity.first_name, identity.middle_name, identity.last_name)
        if part
    )
    if full and full.casefold() != item.name.casefold():
        rows.append(DisplayRow("Full name", full, "text"))
    address = _address(identity)
    if address:
        rows.append(DisplayRow("Address", address, "text"))
    if identity.company:
        rows.append(DisplayRow("Company", identity.company, "text"))
    if identity.email:
        rows.append(DisplayRow("Email", identity.email, "text"))
    if identity.phone:
        rows.append(DisplayRow("Phone", identity.phone, "text"))
    if identity.username:
        rows.append(DisplayRow("Username", identity.username, "text"))
    if identity.ssn:
        rows.append(DisplayRow("ID / tax number", identity.ssn, "secret"))
    if identity.passport_number:
        rows.append(DisplayRow("Passport", identity.passport_number, "secret"))
    if identity.license_number:
        rows.append(DisplayRow("Licence number", identity.license_number, "secret"))
    return rows


def _ssh_rows(item: Item) -> list[DisplayRow]:
    key = item.ssh_key
    assert key is not None
    rows = [
        DisplayRow(
            "",
            "A key for logging into a computer, not a website password. "
            "You only need this page if a technical person is helping.",
            "blurb",
        )
    ]
    if key.fingerprint:
        rows.append(DisplayRow("Fingerprint", key.fingerprint, "mono-line"))
    if key.public_key:
        rows.append(DisplayRow("Public key", key.public_key, "mono"))
    if key.private_key:
        rows.append(DisplayRow("Private key", key.private_key, "mono"))
    return rows


def _custom_rows(item: Item) -> tuple[list[DisplayRow], list[DisplayRow]]:
    normal: list[DisplayRow] = []
    others: list[DisplayRow] = []
    login = item.login
    for custom in item.fields:
        value = custom.value
        style = "text"
        if custom.type == 3:
            if custom.linked_id == 100 and login and login.username:
                value = login.username
            elif custom.linked_id == 101 and login and login.password:
                value = login.password
                style = "secret"
            else:
                continue
        if not custom.name and not value:
            continue
        if not value:
            continue
        name = custom.name or "Field"
        lowered = name.casefold()
        if custom.type == 1 or any(word in lowered for word in _SECRET_NAMES):
            style = "secret"
        elif custom.type == 2:
            style = "text"
        target = others if custom.other else normal
        target.append(DisplayRow(name, value, style))
        if style == "secret":
            hint = lookalike_hint(value)
            if hint and is_grouped(value):
                target.append(DisplayRow("", hint, "hint"))
    return normal, others


def _history_rows(item: Item) -> list[DisplayRow]:
    dated: list[tuple[str, HistoryEntry]] = []
    for entry in item.password_history:
        if not entry.password:
            continue
        dated.append((_history_sort_key(entry.last_used), entry))
    dated.sort(key=lambda pair: pair[0], reverse=True)
    rows: list[DisplayRow] = []
    for _, entry in dated:
        label = "Previous password"
        when = _format_history_date(entry.last_used)
        if when:
            label = f"Previous password ({when})"
        rows.append(DisplayRow(label, entry.password, "secret"))
    return rows


def _address(identity) -> str | None:
    lines: list[str] = []
    for value in (identity.address1, identity.address2, identity.address3):
        if value:
            lines.append(value)
    locality = " ".join(
        part for part in (identity.city, identity.state, identity.postal_code) if part
    )
    if locality:
        lines.append(locality)
    if identity.country:
        lines.append(identity.country)
    if not lines:
        return None
    return "\n".join(lines)


def _expiry(month: str | None, year: str | None) -> str | None:
    if month and year:
        return f"{month} / {year}"
    return month or year


def _group_names(item: Item, vault: Vault) -> list[str]:
    if vault.kind == "organisation" or (vault.collections and not vault.folders):
        names = [collection.name for collection in vault.collections if collection.id in item.collection_ids]
        if names:
            return names
        if item.folder_id:
            for folder in vault.folders:
                if folder.id == item.folder_id:
                    return [folder.name]
        return [UNCOLLECTED if vault.kind == "organisation" else UNFILED]
    if item.folder_id:
        for folder in vault.folders:
            if folder.id == item.folder_id:
                return [folder.name]
    if item.collection_ids and vault.collections:
        names = [collection.name for collection in vault.collections if collection.id in item.collection_ids]
        if names:
            return names
    return [UNFILED]


def _kept(item: Item, names: list[str], options: Options) -> bool:
    if options.include_folders and not any(_matches(name, options.include_folders) for name in names):
        return False
    if options.exclude_folders and names and all(_matches(name, options.exclude_folders) for name in names):
        return False
    if options.exclude_names and _matches(item.name, options.exclude_names):
        return False
    return True


def _matches(name: str, patterns: list[str]) -> bool:
    folded = name.casefold()
    for pattern in patterns:
        if pattern and fnmatch(folded, pattern.casefold()):
            return True
    return False


def _display_group(item: Item, names: list[str], options: Options) -> tuple[str, list[str]]:
    if options.group_by == "none":
        return "All accounts", []
    if options.group_by == "type":
        plural = {
            LOGIN: "Logins",
            NOTE: "Notes",
            CARD: "Cards",
            IDENTITY: "Identities",
            SSH: "SSH keys",
        }
        return plural.get(item.type, "Other"), []
    primary = sorted(names, key=_group_sort_key)[0]
    extras = [name for name in sorted(names, key=_group_sort_key) if name != primary]
    return primary, extras


def _group_sort_key(name: str) -> tuple[int, str]:
    if name in {UNFILED, UNCOLLECTED, "All accounts"}:
        return (2, name.casefold())
    if name in {"Logins", "Notes", "Cards", "Identities", "SSH keys", "Other"}:
        order = ["Logins", "Notes", "Cards", "Identities", "SSH keys", "Other"]
        return (0, f"{order.index(name):02d}")
    return (1, name.casefold())


def _entry_sort_key(entry: Entry, sort: str) -> tuple:
    if sort == "type":
        kind_order = {"login": 0, "note": 1, "card": 2, "identity": 3, "ssh": 4}
        return (kind_order.get(entry.kind, 9), entry.name.casefold())
    return (entry.name.casefold(),)


def _unknown_folder_warnings(vault: Vault, options: Options) -> list[str]:
    known = [folder.name for folder in vault.folders] + [collection.name for collection in vault.collections]
    known.extend([UNFILED, UNCOLLECTED])
    warnings: list[str] = []
    for pattern in options.include_folders:
        if pattern and not any(_matches(name, [pattern]) for name in known):
            warnings.append(f"No folder or collection matched {pattern!r}.")
    return warnings


def _format_history_date(value: str | None) -> str:
    if not value:
        return ""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return ""
    return human_date(parsed.date())


def _history_sort_key(value: str | None) -> str:
    if not value:
        return ""
    return value

