"""Google Password Manager and the Chromium browsers share one CSV shape."""

from __future__ import annotations

from bw_legacy.errors import ExportError
from bw_legacy.importers.common import cell, decode_text, header_set, read_csv, refuse_known_container
from bw_legacy.models import Vault
from bw_legacy.values import humanize
from bw_legacy.vaultbuild import VaultBuilder, add_field, login_item

_KNOWN = {"name", "url", "username", "password", "note", "notes"}

_HOW = """\
In the browser, open the password settings and choose Export passwords or
Download file. The file is a CSV. It is not encrypted.

  • Chrome: ⋮ → Passwords and autofill → Google Password Manager → Settings
    → Export passwords → Download file.
  • Edge: … → Settings → Passwords (or edge://wallet/passwords), then
    … → Export passwords. The phone apps cannot export.
  • Brave: Settings → Autofill → Password Manager → Settings → Export
    passwords → Download file. Or brave://settings/passwords.
  • Opera: Settings → Advanced → Privacy and security → Passwords, then
    Settings in that panel → Export passwords → Download file.
    Or opera://password-manager/settings.
  • Vivaldi: Settings → Privacy and Security → Passwords → Export passwords.
    Or the menu File → Export → Export Passwords. Or vivaldi:password-manager/settings.

The computer will ask for your login password before it writes the file.
Pass --format chrome, edge, brave, opera, or vivaldi if you want that name
on the cover. Without it, the cover says Google Password Manager, because
the file itself does not say which browser saved it."""


def load_chrome(raw: bytes, label: str) -> Vault:
    return _load(raw, label, "Google Chrome")


def load_edge(raw: bytes, label: str) -> Vault:
    return _load(raw, label, "Microsoft Edge")


def load_brave(raw: bytes, label: str) -> Vault:
    return _load(raw, label, "Brave")


def load_opera(raw: bytes, label: str) -> Vault:
    return _load(raw, label, "Opera")


def load_vivaldi(raw: bytes, label: str) -> Vault:
    return _load(raw, label, "Vivaldi")


def load_google(raw: bytes, label: str) -> Vault:
    return _load(raw, label, "Google Password Manager")


def _load(raw: bytes, label: str, source: str) -> Vault:
    refuse_known_container(raw, label)
    text = decode_text(raw, label)
    headers, rows = read_csv(text, label)
    found = header_set(headers)
    if not {"name", "url", "username", "password"} <= found:
        raise ExportError(
            f"{label} does not look like a {source} password CSV.\n"
            "The header row should be name, url, username, password "
            "(a note column is fine too).\n\n" + _HOW
        )
    builder = VaultBuilder(source)
    for row in rows:
        item = login_item(
            cell(row, "name") or "(no name)",
            username=cell(row, "username"),
            password=cell(row, "password"),
            uris=[cell(row, "url") or ""],
            notes=cell(row, "note", "notes"),
        )
        for key, value in row.items():
            if key in _KNOWN or not value.strip():
                continue
            add_field(item, humanize(key), value, other=True)
        if row.get("__extra__"):
            add_field(item, "Extra", row["__extra__"], other=True)
        builder.add(item)
    if not builder.vault.items:
        raise ExportError(f"{label} has a password CSV header but no accounts.")
    return builder.vault
