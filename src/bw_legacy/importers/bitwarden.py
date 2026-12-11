"""Bitwarden JSON and CSV. Encrypted exports are refused by the existing parser."""

from __future__ import annotations

from bw_legacy.errors import ExportError
from bw_legacy.importers.common import decode_text, is_kdbx, refuse_known_container
from bw_legacy.models import Vault
from bw_legacy.parse import load_text
from bw_legacy.sources import unlock_for


def load_bitwarden(raw: bytes, label: str) -> Vault:
    refuse_known_container(raw, label)
    if is_kdbx(raw):
        raise ExportError(
            f"{label} is a KeePass database, not a Bitwarden export.\n"
            "Export Bitwarden as an unencrypted .json file."
        )
    text = decode_text(raw, label)
    try:
        vault = load_text(text, label=label)
    except ExportError as exc:
        lowered = exc.message.lower()
        if "password-protected" in lowered or "account-restricted" in lowered or "locked" in lowered or "encrypted" in lowered:
            raise
        raise ExportError(
            f"{label} does not look like an unencrypted Bitwarden JSON or CSV export.\n\n"
            "In the web vault or the desktop app: Settings → Export vault, and choose "
            "file format .json (not .json (Encrypted)).\n"
            "Or, on this computer:\n"
            "  bw export --format json --output bitwarden-export.json\n\n"
            "After you print, delete the file:\n"
            "  shred -u bitwarden-export.json"
        ) from exc
    if not vault.sources:
        vault.sources = ["Bitwarden"]
    if not vault.unlock_help:
        vault.unlock_title, vault.unlock_help = unlock_for(vault.sources)
    for item in vault.items:
        if not item.origin:
            item.origin = "Bitwarden"
    return vault
