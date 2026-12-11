"""Shared reading helpers. Files stay on this computer; nothing is decrypted."""

from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

from bw_legacy.errors import ExportError, refused_encrypted
from bw_legacy.values import as_prose

KDBX_PREFIX = b"\x03\xd9\xa2\x9a"

ONEPASSWORD_HOW = """\
Export an unencrypted file from the 1Password app:

  • Mac, 1Password 8: File → Export. Choose the account, enter your account
    password, choose 1PUX (or CSV), then Export Data.
  • Windows and Linux, 1Password 8: the … menu at the top of the sidebar →
    Export, then choose 1PUX.
  • 1Password 7: select the items, right-click, Export, and choose CSV.

1Password's .1pux export is already unencrypted. Do not use an OPVault, and
do not use a backup that asked you for an extra password. The web app does
not export a full vault; use the desktop app. CSV only includes logins, so
prefer 1PUX if you have cards, notes, or identities."""

KEEPASS_HOW = """\
Export an unencrypted copy. This program cannot open a .kdbx or .kdb database.

  • KeePass 2: File → Export → KeePass XML (2.x). CSV also works; XML keeps
    more of the fields.
  • KeePassXC: Database → Export, then choose XML or CSV.
  • If this file came from Keeper: account menu → Settings → Export, and
    choose CSV or JSON. Do not choose encrypted KeePass (.kdbx)."""

DASHLANE_HOW = """\
Export the unencrypted CSV, not the secure .dash archive.

  • Dashlane on the web: open the Vault menu (top left) → Settings →
    Export data → Export to CSV. Unlock if asked.
  • The same Export data screen is in the browser extension and the mobile
    app.

Dashlane downloads a ZIP of CSV files (logins, IDs, payments, personal info,
and secure notes). Pass this program that ZIP, or any one of the CSV files
inside it. A .dash file is encrypted and is the wrong file."""

PROTON_HOW = """\
Export the unencrypted ZIP or the CSV. Do not choose the PGP-encrypted ZIP.

  • Browser extension: the ☰ menu, then the gear, then Export.
  • Web app: the gear at the bottom left, then Export.
  • Windows app: the ☰ menu, then the gear, then Export.

The phone apps cannot export. Use a computer. CSV leaves out custom fields,
so prefer the unencrypted ZIP when you can."""

ENPASS_HOW = """\
In the Enpass desktop app: File → Export, choose the vault, and choose .json.
Do not put a password on the export if Enpass offers one. A vault file
(.enpassdb) or a password-protected backup cannot be read here."""

KEEPER_HOW = """\
In the Keeper Web Vault or Desktop app: open the account menu → Settings →
Export. Choose CSV or JSON, then Export. Enter your master password if asked.
Do not choose PDF, and do not choose encrypted KeePass (.kdbx). On a company
account an administrator may have turned export off."""


def read_raw(path: Path) -> bytes:
    try:
        raw = path.read_bytes()
    except FileNotFoundError as exc:
        raise ExportError(f"Cannot find {path}.") from exc
    except OSError as exc:
        raise ExportError(f"Cannot read {path}: {exc.strerror or exc}.") from exc
    if not raw.strip():
        raise ExportError(f"{path} is empty.")
    return raw


def decode_text(raw: bytes, label: str) -> str:
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        try:
            return raw.decode("utf-16")
        except UnicodeError as exc:
            raise ExportError(f"{label} is not valid text.") from exc
    try:
        return raw.decode("utf-8-sig")
    except UnicodeError as exc:
        raise ExportError(
            f"{label} is not a text file this program can read. "
            "Export again as an unencrypted CSV, JSON, or XML file."
        ) from exc


def is_kdbx(raw: bytes) -> bool:
    return raw.startswith(KDBX_PREFIX)


def is_pgp(raw: bytes) -> bool:
    return raw.lstrip().startswith(b"-----BEGIN PGP")


def refuse_known_container(raw: bytes, label: str) -> None:
    """Refuse formats that are encrypted by design, before any parsing."""
    suffix = Path(label).suffix.lower()
    if is_kdbx(raw) or suffix in {".kdbx", ".kdb"}:
        raise ExportError(refused_encrypted("KeePass", KEEPASS_HOW))
    if suffix == ".dash" or raw.startswith(b"DASH"):
        raise ExportError(refused_encrypted("Dashlane", DASHLANE_HOW))
    if suffix == ".opvault":
        raise ExportError(refused_encrypted("1Password", ONEPASSWORD_HOW))
    if is_pgp(raw) or suffix == ".pgp":
        raise ExportError(refused_encrypted("Proton Pass", PROTON_HOW))
    if suffix in {".enpassdb", ".walletx", ".enpassbackup"} or raw.upper().startswith(b"ENPASS"):
        raise ExportError(refused_encrypted("Enpass", ENPASS_HOW))


def open_zip(raw: bytes, label: str, product: str, how: str) -> zipfile.ZipFile:
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise ExportError(
            f"{label} is not a valid ZIP archive. Export it again from {product}."
        ) from exc
    for info in archive.infolist():
        if info.flag_bits & 0x1:
            raise ExportError(refused_encrypted(product, how))
    return archive


def read_csv(text: str, label: str) -> tuple[list[str], list[dict[str, str]]]:
    sample = text.lstrip("\ufeff").lstrip()
    if not sample.strip():
        raise ExportError(f"{label} is empty.")
    lines = sample.splitlines()
    delimiter = ","
    if lines and lines[0].lower().startswith("sep=") and len(lines[0]) <= 8:
        mark = lines[0][4:5]
        delimiter = mark or ","
        sample = "\n".join(lines[1:])
        lines = sample.splitlines()
    header = lines[0] if lines else ""
    if header.count(";") > header.count(",") and header.count(";") >= 1:
        delimiter = ";"
    elif header.count("\t") > max(header.count(","), header.count(";")) and header.count("\t") >= 2:
        delimiter = "\t"
    try:
        reader = csv.DictReader(io.StringIO(sample), delimiter=delimiter)
        if not reader.fieldnames:
            raise ExportError(f"{label} has no header row.")
        headers = [name.strip() for name in reader.fieldnames if name]
        rows: list[dict[str, str]] = []
        for raw in reader:
            row: dict[str, str] = {}
            extras: list[str] = []
            for key, value in raw.items():
                if key is None:
                    if isinstance(value, list):
                        extras.extend(str(item) for item in value if item)
                    elif value:
                        extras.append(str(value))
                    continue
                row[key.strip().lower()] = "" if value is None else str(value)
            if extras:
                row["__extra__"] = "\n".join(extras)
            if any(value.strip() for value in row.values()):
                rows.append(row)
    except csv.Error as exc:
        raise ExportError(f"{label} could not be read as CSV ({exc}).") from exc
    if not headers:
        raise ExportError(f"{label} has no header row.")
    return headers, rows


def header_set(headers: list[str]) -> set[str]:
    return {name.strip().lower() for name in headers if name and name.strip()}


def cell(row: dict[str, str], *keys: str) -> str | None:
    for key in keys:
        value = row.get(key.lower())
        if value is None or value == "":
            continue
        return value
    return None


def truthy(value: str | None) -> bool:
    if not value:
        return False
    return value.strip().lower() in {"1", "true", "yes", "y"}


def split_list(value: str | None) -> list[str]:
    text = as_prose(value)
    if not text:
        return []
    if "\n" in text:
        parts = text.splitlines()
    elif ";" in text and "," not in text:
        parts = text.split(";")
    else:
        parts = text.split(",")
    return [part.strip() for part in parts if part.strip()]
