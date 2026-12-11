"""Firefox login CSV from about:logins."""

from __future__ import annotations

from urllib.parse import urlparse

from bw_legacy.errors import ExportError
from bw_legacy.importers.common import cell, decode_text, header_set, read_csv, refuse_known_container
from bw_legacy.models import Vault
from bw_legacy.values import humanize
from bw_legacy.vaultbuild import VaultBuilder, add_field, login_item

_SKIP = {
    "url",
    "username",
    "password",
    "httprealm",
    "formactionorigin",
    "guid",
    "timecreated",
    "timelastused",
    "timepasswordchanged",
}

_HOW = """\
In Firefox: open the menu and choose Passwords (the address about:logins).
Then the menu at the top right of that page → Export Logins… (some versions
say Export Passwords…). Confirm the warning. If Firefox asks for a Primary
Password, that is the password that unlocks the browser, not a file password.
The CSV itself is unencrypted. Firefox on a phone cannot export this file;
use Firefox on a computer."""


def load_firefox(raw: bytes, label: str) -> Vault:
    refuse_known_container(raw, label)
    text = decode_text(raw, label)
    headers, rows = read_csv(text, label)
    found = header_set(headers)
    if not {"url", "username", "password"} <= found or "httprealm" not in found and "formactionorigin" not in found and "guid" not in found:
        raise ExportError(
            f"{label} does not look like a Firefox login CSV.\n"
            "The header includes url, username, password, and httpRealm.\n\n" + _HOW
        )
    builder = VaultBuilder("Firefox")
    for row in rows:
        url = cell(row, "url") or ""
        username = cell(row, "username")
        item = login_item(
            _name(url, username),
            username=username,
            password=cell(row, "password"),
            uris=[url] if url else [],
        )
        realm = cell(row, "httprealm")
        if realm:
            add_field(item, "Sign-in prompt", realm, other=True)
        origin = cell(row, "formactionorigin")
        if origin and origin.rstrip("/") != url.rstrip("/"):
            add_field(item, "Sign-in form", origin, other=True)
        for key, value in row.items():
            if key in _SKIP or not value.strip():
                continue
            add_field(item, humanize(key), value, other=True)
        builder.add(item)
    if not builder.vault.items:
        raise ExportError(f"{label} has a Firefox header but no logins.")
    return builder.vault


def _name(url: str, username: str | None) -> str:
    parsed = urlparse(url if "://" in url else f"https://{url}")
    host = parsed.hostname or url or "(no name)"
    if username:
        return f"{host} — {username}"
    return host
