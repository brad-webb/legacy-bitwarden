"""Detect an export, read it, and merge several files into one vault.

Nothing is decrypted and nothing is sent over the network.
"""

from __future__ import annotations

import json
from pathlib import Path

from bw_legacy.errors import ExportError
from bw_legacy.importers import LOADERS, load_format
from bw_legacy.importers.common import (
    header_set,
    is_kdbx,
    is_pgp,
    read_csv,
    read_raw,
    refuse_known_container,
)
from bw_legacy.models import LOGIN, NOTE, CustomField, Folder, Item, Vault
from bw_legacy.sources import FORMAT_LIST, unlock_for


def load_exports(paths: list[Path], fmt: str | None = None) -> Vault:
    if not paths:
        raise ExportError("Name at least one export file.")
    vaults = [load_export(path, fmt) for path in paths]
    if len(vaults) == 1:
        return vaults[0]
    return merge_vaults(vaults)


def load_export(path: Path, fmt: str | None = None) -> Vault:
    raw = read_raw(path)
    label = str(path)
    chosen = (fmt or "auto").strip().lower()
    if chosen in {"", "auto"}:
        detected = detect(raw, path)
        return load_format(detected, raw, label)
    if chosen not in LOADERS:
        raise ExportError(f"Unknown format {fmt!r}. Choose one of: {FORMAT_LIST}, or auto.")
    return load_format(chosen, raw, label)


def detect(raw: bytes, path: Path) -> str:
    """Return a format id, or raise a plain-English error."""
    refuse_known_container(raw, path.name if False else str(path))
    suffix = path.suffix.lower()
    if is_kdbx(raw) or suffix in {".kdbx", ".kdb"}:
        from bw_legacy.importers.common import KEEPASS_HOW
        from bw_legacy.errors import refused_encrypted

        raise ExportError(refused_encrypted("KeePass", KEEPASS_HOW))
    if suffix == ".1pux" or (raw.startswith(b"PK") and suffix == ".1pux"):
        return "1password"
    if raw.startswith(b"PK"):
        return _detect_zip(raw, path)
    if is_pgp(raw):
        from bw_legacy.importers.common import PROTON_HOW
        from bw_legacy.errors import refused_encrypted

        raise ExportError(refused_encrypted("Proton Pass", PROTON_HOW))
    text = _text_or_error(raw, str(path))
    stripped = text.lstrip("\ufeff").lstrip()
    if stripped.startswith("<") or "<KeePassFile" in stripped[:800]:
        return "keepass"
    if stripped[:1] in "{[":
        return _detect_json(stripped, str(path))
    return _detect_csv(stripped, path.name)


def merge_vaults(vaults: list[Vault]) -> Vault:
    folders: list[Folder] = []
    folder_ids: dict[str, str] = {}
    items: list[Item] = []
    for vault in vaults:
        id_map: dict[str, str] = {}
        for folder in vault.folders:
            key = folder.name.casefold()
            if key not in folder_ids:
                new_id = f"m{len(folder_ids)}:{key}"
                folder_ids[key] = new_id
                folders.append(Folder(id=new_id, name=folder.name))
            id_map[folder.id] = folder_ids[key]
        collections = {collection.id: collection.name for collection in vault.collections}
        origin = vault.sources[0] if vault.sources else ""
        for item in vault.items:
            if item.folder_id in id_map:
                item.folder_id = id_map[item.folder_id]
            elif not item.folder_id and item.collection_ids:
                for collection_id in item.collection_ids:
                    name = collections.get(collection_id)
                    if name:
                        item.folder_id = folder_ids.setdefault(
                            name.casefold(),
                            f"m{len(folder_ids)}:{name.casefold()}",
                        )
                        if not any(folder.id == item.folder_id for folder in folders):
                            folders.append(Folder(id=item.folder_id, name=name))
                        break
            if not item.origin:
                item.origin = origin
            items.append(item)
    items = _dedupe(items)
    sources: list[str] = []
    for vault in vaults:
        for source in vault.sources:
            if source not in sources:
                sources.append(source)
    title, help_text = _combined_unlock(vaults, sources)
    kind = "organisation" if any(vault.kind == "organisation" for vault in vaults) and sources == ["Bitwarden"] else "personal"
    if any(vault.kind == "organisation" for vault in vaults) and sources == ["Bitwarden"]:
        kind = "organisation"
    return Vault(
        folders=folders,
        collections=[],
        items=items,
        kind=kind,
        sources=sources or ["Bitwarden"],
        unlock_title=title,
        unlock_help=help_text,
    )


def _combined_unlock(vaults: list[Vault], sources: list[str]) -> tuple[str, str]:
    titles: list[str] = []
    helps: list[str] = []
    for vault in vaults:
        names = vault.sources or ["Bitwarden"]
        fallback_title, fallback_help = unlock_for(names)
        title = vault.unlock_title or fallback_title
        help_text = vault.unlock_help or fallback_help
        if title not in titles:
            titles.append(title)
        if help_text not in helps:
            helps.append(help_text)
    if len(titles) == 1:
        return titles[0], "\n\n".join(helps)
    return "Master passwords", "\n\n".join(helps)


def _dedupe(items: list[Item]) -> list[Item]:
    kept: list[Item] = []
    index: dict[tuple, int] = {}
    deleted: list[Item] = []
    for item in items:
        if item.deleted:
            deleted.append(item)
            continue
        key = _fingerprint(item)
        if key not in index:
            index[key] = len(kept)
            kept.append(item)
            continue
        current = kept[index[key]]
        if _score(item) > _score(current):
            _fill(item, current)
            kept[index[key]] = item
        else:
            _fill(current, item)
    return kept + deleted


def _fingerprint(item: Item) -> tuple:
    login = item.login
    card = item.card
    user = (login.username or "").strip().casefold() if login else ""
    password = login.password if login and login.password is not None else ""
    urls = tuple(sorted(_norm_url(uri) for uri in (login.uris if login else []) if _norm_url(uri)))
    number = "".join(ch for ch in (card.number or "") if ch.isdigit()) if card else ""
    notes = (item.notes or "").strip() if item.type == NOTE else ""
    ident = ""
    if item.identity:
        ident = "|".join(
            part.strip().casefold()
            for part in (
                item.identity.email or "",
                item.identity.ssn or "",
                item.identity.passport_number or "",
                item.identity.license_number or "",
            )
            if part.strip()
        )
    return (item.type, item.name.strip().casefold(), user, password, urls, number, ident, notes)


def _norm_url(uri: str) -> str:
    text = uri.strip().lower()
    if not text:
        return ""
    text = text.split("?", 1)[0].split("#", 1)[0]
    if text.endswith("/"):
        text = text[:-1]
    return text


def _score(item: Item) -> int:
    score = len(item.fields) + len(item.password_history)
    if item.notes:
        score += 1 + len(item.notes) // 40
    if item.login:
        score += sum(bool(part) for part in (item.login.username, item.login.password, item.login.totp))
        score += len(item.login.uris) + len(item.login.passkey_sites)
    if item.card and item.card.number:
        score += 3
    if item.identity:
        score += 2
    if item.ssh_key and item.ssh_key.private_key:
        score += 2
    if item.type == LOGIN:
        score += 1
    return score


def _fill(winner: Item, other: Item) -> None:
    if winner.login and other.login:
        if not winner.login.username and other.login.username:
            winner.login.username = other.login.username
        if not winner.login.password and other.login.password:
            winner.login.password = other.login.password
        if not winner.login.totp and other.login.totp:
            winner.login.totp = other.login.totp
        for uri in other.login.uris:
            if uri not in winner.login.uris:
                winner.login.uris.append(uri)
        for site in other.login.passkey_sites:
            if site not in winner.login.passkey_sites:
                winner.login.passkey_sites.append(site)
    elif other.login and winner.login is None:
        winner.login = other.login
    if not winner.notes and other.notes:
        winner.notes = other.notes
    elif winner.notes and other.notes and other.notes.strip() not in winner.notes:
        winner.notes = winner.notes.rstrip() + "\n\n" + other.notes.strip()
    if winner.card and other.card:
        for attr in ("cardholder_name", "brand", "number", "exp_month", "exp_year", "code"):
            if not getattr(winner.card, attr) and getattr(other.card, attr):
                setattr(winner.card, attr, getattr(other.card, attr))
    elif other.card and winner.card is None:
        winner.card = other.card
    seen = {(field.name, field.value) for field in winner.fields}
    for field in other.fields:
        if (field.name, field.value) not in seen:
            winner.fields.append(field)
            seen.add((field.name, field.value))
    if not winner.folder_id and other.folder_id:
        winner.folder_id = other.folder_id
    for old in other.password_history:
        if old.password and all(entry.password != old.password for entry in winner.password_history):
            winner.password_history.append(old)
    if other.origin and other.origin != (winner.origin or ""):
        already = any(field.name == "Also saved in" and other.origin in (field.value or "") for field in winner.fields)
        if not already:
            winner.fields.append(CustomField(name="Also saved in", value=other.origin, type=0, other=False))


def _detect_zip(raw: bytes, path: Path) -> str:
    import io
    import zipfile

    from bw_legacy.importers.common import PROTON_HOW
    from bw_legacy.errors import refused_encrypted

    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise ExportError(f"{path} is not a valid ZIP archive.") from exc
    if any(info.flag_bits & 0x1 for info in archive.infolist()):
        raise ExportError(
            refused_encrypted(
                "ZIP",
                "This archive has a password of its own. Export again and do not add a password. "
                "Use the unencrypted file the password manager offers (a 1Password .1pux, a Dashlane "
                "CSV ZIP, or a Proton Pass unencrypted ZIP).",
            )
        )
    names = [info.filename for info in archive.infolist() if not info.is_dir()]
    lowered = [name.lower() for name in names]
    if any(name.endswith("export.data") for name in lowered):
        return "1password"
    if any(name.endswith(".pgp") for name in lowered) and not any(name.endswith(".json") for name in lowered):
        raise ExportError(refused_encrypted("Proton Pass", PROTON_HOW))
    csv_names = [name for name in names if name.lower().endswith(".csv")]
    dashlane_names = ("credentials.csv", "securenotes.csv", "payments.csv", "ids.csv", "personalinfo.csv")
    if any(name.lower().endswith(dash) or Path(name).name.lower() in dashlane_names for name in csv_names for dash in dashlane_names):
        return "dashlane"
    json_names = [name for name in names if name.lower().endswith(".json")]
    if json_names:
        json_names.sort(key=lambda name: (0 if name.lower().endswith("data.json") else 1, name))
        payload = archive.read(json_names[0])
        text = _text_or_error(payload, f"{path} ({json_names[0]})")
        try:
            return _detect_json(text.lstrip("\ufeff").lstrip(), f"{path} ({json_names[0]})")
        except ExportError:
            if "proton" in json_names[0].lower() or json_names[0].lower().endswith("data.json"):
                return "proton"
            raise
    if len(csv_names) >= 2:
        return "dashlane"
    if len(csv_names) == 1:
        text = _text_or_error(archive.read(csv_names[0]), f"{path} ({csv_names[0]})")
        return _detect_csv(text, Path(csv_names[0]).name)
    raise ExportError(_unknown(str(path)))


def _detect_json(text: str, label: str) -> str:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ExportError(
            f"{label} is not valid JSON ({exc.msg} on line {exc.lineno}). "
            "Export the vault again as an unencrypted file."
        ) from exc
    if isinstance(data, dict):
        if _is_onepassword(data):
            return "1password"
        if _is_proton(data):
            return "proton"
        if "records" in data:
            if isinstance(data.get("records"), str) or data.get("encrypted") is True:
                from bw_legacy.importers.common import KEEPER_HOW
                from bw_legacy.errors import refused_encrypted

                raise ExportError(refused_encrypted("Keeper", KEEPER_HOW))
            if isinstance(data.get("records"), list):
                return "keeper"
        if _is_enpass(data):
            return "enpass"
        if _is_bitwarden(data):
            return "bitwarden"
    if isinstance(data, list) and data and isinstance(data[0], dict):
        if _enpass_item(data[0]):
            return "enpass"
        return "bitwarden"
    if isinstance(data, str) and data.startswith("2."):
        return "bitwarden"
    raise ExportError(_unknown(label))


def _is_onepassword(data: dict) -> bool:
    accounts = data.get("accounts")
    return (
        isinstance(accounts, list)
        and bool(accounts)
        and isinstance(accounts[0], dict)
        and "vaults" in accounts[0]
    )


def _is_proton(data: dict) -> bool:
    vaults = data.get("vaults")
    if isinstance(vaults, dict) and vaults:
        sample = next(iter(vaults.values()))
        return isinstance(sample, dict) and "items" in sample
    if isinstance(vaults, list) and vaults and isinstance(vaults[0], dict) and "items" in vaults[0]:
        return "accounts" not in data
    return False


def _is_enpass(data: dict) -> bool:
    items = data.get("items")
    return isinstance(items, list) and bool(items) and _enpass_item(items[0])


def _enpass_item(item: object) -> bool:
    if not isinstance(item, dict):
        return False
    fields = item.get("fields")
    if isinstance(fields, list) and fields and isinstance(fields[0], dict) and "label" in fields[0]:
        return True
    return False


def _is_bitwarden(data: dict) -> bool:
    if "passwordProtected" in data or "encKeyValidation_DO_NOT_EDIT" in data:
        return True
    if data.get("encrypted") is True:
        return True
    items = data.get("items") if isinstance(data.get("items"), list) else data.get("ciphers")
    if isinstance(items, list):
        if items and _enpass_item(items[0]):
            return False
        return True
    return "folders" in data


def _detect_csv(text: str, filename: str) -> str:
    try:
        headers, _rows = read_csv(text, filename)
    except ExportError as exc:
        raise ExportError(_unknown(filename) + "\n\n" + exc.message) from exc
    found = header_set(headers)
    base = Path(filename).name.lower()

    def has(*names: str) -> bool:
        return all(name in found for name in names)

    if base in {"credentials.csv", "securenotes.csv", "ids.csv", "payments.csv", "personalinfo.csv"}:
        return "dashlane"
    if "login_password" in found or has("login_uri", "login_username"):
        return "bitwarden"
    if has("folder", "type", "name", "login_uri"):
        return "bitwarden"
    if has("url", "username", "password", "extra", "name", "grouping"):
        return "lastpass"
    if has("name", "url", "username", "password") and (
        {"cardholdername", "cardnumber", "additional_urls", "full_name", "custom_fields", "expirydate"} & found
    ):
        return "nordpass"
    if has("title", "password", "username") and ({"otpsecret", "otpurl", "username2"} & found or ("category" in found and "url" in found)):
        return "dashlane"
    if "cc_number" in found or (has("type", "account_name") and {"expiration_month", "account_number"} & found):
        return "dashlane"
    if "place_of_issue" in found or (has("type", "number") and "issue_date" in found):
        return "dashlane"
    if "item_name" in found and ("first_name" in found or "type" in found):
        return "dashlane"
    if found <= {"title", "note", "notes", "category"} and "title" in found and {"note", "notes"} & found:
        return "dashlane"
    if has("title", "login", "password") and {"login_url", "website address"} & found:
        return "keeper"
    if "pwd" in found and has("name", "url"):
        return "roboform"
    if "httprealm" in found or "formactionorigin" in found or ("guid" in found and "timecreated" in found):
        return "firefox"
    if has("group", "title", "username", "password", "url"):
        return "keepass"
    if has("account", "login name", "password") and {"web site", "comments"} & found:
        return "keepass"
    if has("title", "username", "password") and {"favorite", "archived", "tags"} & found:
        return "1password"
    if found in (
        {"title", "notes", "username", "password", "url"},
        {"title", "note", "username", "password", "url"},
    ):
        return "1password"
    if has("name", "url", "username", "password", "totp") and "title" not in found:
        return "proton"
    if has("title", "url", "username", "password") and "favorite" not in found and "grouping" not in found:
        return "apple"
    if has("name", "url", "username", "password") and "title" not in found and "grouping" not in found:
        return "google"
    raise ExportError(_unknown(filename))


def _text_or_error(raw: bytes, label: str) -> str:
    from bw_legacy.importers.common import decode_text

    return decode_text(raw, label)


def _unknown(label: str) -> str:
    return (
        f"Could not tell which password manager wrote {label}.\n\n"
        "legacy-print reads unencrypted exports from Bitwarden, 1Password, LastPass, "
        "Dashlane, Keeper, NordPass, Proton Pass, KeePass, RoboForm, Enpass, Apple "
        "Passwords, Safari, Chrome and the other Chromium browsers, and Firefox.\n\n"
        "If you know the program, run the command again with --format and one of:\n"
        f"  {FORMAT_LIST}\n\n"
        "Encrypted files are refused on purpose: a Bitwarden \".json (Encrypted)\" export, "
        "a 1Password OPVault, a KeePass .kdbx, a Dashlane .dash archive, and a Proton Pass "
        "PGP zip. Export an unencrypted file instead. The README has the steps."
    )


