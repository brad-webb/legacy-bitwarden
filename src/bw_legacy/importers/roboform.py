"""RoboForm CSV export."""

from __future__ import annotations

from bw_legacy.errors import ExportError
from bw_legacy.importers.common import cell, decode_text, header_set, read_csv, refuse_known_container
from bw_legacy.models import Vault
from bw_legacy.values import humanize
from bw_legacy.vaultbuild import VaultBuilder, add_field, login_item, note_item

_HOW = """\
RoboForm exports CSV from the extension or the desktop app. Identities and
the cards stored inside them are not in the login CSV; export Logins, and
also Notes if you keep any.

  • Browser extension: the RoboForm icon → the ⋯ menu → Settings →
    Account & Data → Export. Enter your master password. The file is saved
    to Downloads.
  • Windows: the RoboForm icon in the taskbar → Options → Account & Data →
    Export. Choose CSV file, then the data (Logins, and Notes if you want
    them).
  • Mac: the RoboForm menu-bar icon → the ⋯ menu → Settings → Account &
    Data → Export…. Choose CSV file.

Do not choose an HTML printout if a CSV is offered. The CSV is unencrypted."""


def load_roboform(raw: bytes, label: str) -> Vault:
    refuse_known_container(raw, label)
    text = decode_text(raw, label)
    headers, rows = read_csv(text, label)
    found = header_set(headers)
    if "pwd" not in found or not {"name", "url"} <= found:
        raise ExportError(
            f"{label} does not look like a RoboForm CSV.\n"
            "The header should include Name, Url, Login, and Pwd.\n\n" + _HOW
        )
    builder = VaultBuilder("RoboForm")
    known = {"name", "url", "matchurl", "login", "pwd", "note", "notes", "folder", "rf_fieldsv2", "rffields"}
    for row in rows:
        url = cell(row, "url")
        match = cell(row, "matchurl")
        uris = []
        if url:
            uris.append(url)
        if match and match != url:
            uris.append(match)
        password = cell(row, "pwd")
        username = cell(row, "login")
        notes = cell(row, "note", "notes")
        folder = builder.folder_id(cell(row, "folder"))
        if password or username or uris:
            item = login_item(
                cell(row, "name"),
                username=username,
                password=password,
                uris=uris,
                notes=notes,
                folder_id=folder,
            )
        else:
            item = note_item(cell(row, "name"), notes, folder_id=folder)
        for key, value in row.items():
            if key in known or not value.strip():
                continue
            add_field(item, humanize(key), value, other=True)
        builder.add(item)
    if not builder.vault.items:
        raise ExportError(f"{label} has a RoboForm header but no logins.")
    return builder.vault
