"""Apple Passwords and older Safari exports share one CSV shape."""

from __future__ import annotations

from bw_legacy.errors import ExportError
from bw_legacy.importers.common import cell, decode_text, header_set, read_csv, refuse_known_container
from bw_legacy.models import Vault
from bw_legacy.values import humanize
from bw_legacy.vaultbuild import VaultBuilder, add_field, login_item, note_item

_KNOWN = {"title", "url", "username", "password", "notes", "note", "otpauth"}

_HOW = """\
On a Mac with the Passwords app (macOS Sequoia and later): open Passwords,
then File → Export All Passwords to File…, and confirm Export Passwords.
The file is usually called Passwords.csv. It is not encrypted. Wi-Fi
passwords, passwords in a shared group you did not create, and Sign in
with Apple are not included.

On an older Mac, the same kind of file comes from Safari → Settings →
Passwords (the menu wording has varied). Older files may only have Title,
URL, Username, and Password.

The iPhone and iPad Passwords app can export to another app, but not to
this CSV. Use a Mac for the file. Pass --format safari if you want the
cover to say Safari rather than Apple Passwords."""


def load_apple(raw: bytes, label: str) -> Vault:
    return _load(raw, label, "Apple Passwords")


def load_safari(raw: bytes, label: str) -> Vault:
    return _load(raw, label, "Safari")


def _load(raw: bytes, label: str, source: str) -> Vault:
    refuse_known_container(raw, label)
    text = decode_text(raw, label)
    headers, rows = read_csv(text, label)
    found = header_set(headers)
    if not {"title", "url", "username", "password"} <= found:
        raise ExportError(
            f"{label} does not look like an {source} CSV.\n"
            "The header row should start Title, URL, Username, Password.\n\n" + _HOW
        )
    builder = VaultBuilder(source)
    for row in rows:
        title = cell(row, "title") or "(no name)"
        username = cell(row, "username")
        password = cell(row, "password")
        url = cell(row, "url")
        notes = cell(row, "notes", "note")
        totp = cell(row, "otpauth")
        if password or username or url or totp:
            item = login_item(title, username=username, password=password, uris=[url or ""], totp=totp, notes=notes)
        else:
            item = note_item(title, notes)
        for key, value in row.items():
            if key in _KNOWN or not value.strip():
                continue
            add_field(item, humanize(key), value, other=True)
        builder.add(item)
    if not builder.vault.items:
        raise ExportError(f"{label} has an {source} header but no accounts.")
    return builder.vault
