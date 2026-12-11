"""1Password 1PUX (a ZIP of JSON) and the 1Password 8 CSV."""

from __future__ import annotations

import json

from bw_legacy.errors import ExportError, refused_encrypted
from bw_legacy.importers.common import (
    ONEPASSWORD_HOW,
    cell,
    decode_text,
    header_set,
    open_zip,
    read_csv,
    refuse_known_container,
    split_list,
)
from bw_legacy.models import HistoryEntry, Identity, Item, SshKey, Vault
from bw_legacy.values import as_prose, as_secret, humanize, unix_to_iso
from bw_legacy.vaultbuild import (
    VaultBuilder,
    add_field,
    card_item,
    identity_item,
    login_item,
    note_item,
    split_expiry,
    ssh_item,
)

_CATEGORIES = {
    "001": "login",
    "002": "card",
    "003": "note",
    "004": "identity",
    "005": "password",
    "006": "document",
    "100": "note",
    "101": "note",
    "102": "login",
    "103": "identity",
    "104": "identity",
    "105": "note",
    "106": "identity",
    "107": "note",
    "108": "identity",
    "109": "login",
    "110": "login",
    "111": "login",
    "112": "login",
    "113": "note",
    "114": "ssh",
    "115": "note",
}


def load_1password(raw: bytes, label: str) -> Vault:
    refuse_known_container(raw, label)
    if raw.startswith(b"PK"):
        return _from_zip(raw, label)
    text = decode_text(raw, label).lstrip()
    if text[:1] in "{[":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ExportError(f"{label} is not valid JSON ({exc.msg} on line {exc.lineno}).") from exc
        if isinstance(data, dict) and data.get("encrypted") is True:
            raise ExportError(refused_encrypted("1Password", ONEPASSWORD_HOW))
        if isinstance(data, dict) and isinstance(data.get("accounts"), list):
            return _from_export_data(data, label)
        raise ExportError(
            f"{label} is JSON, but it is not a 1Password export.\n\n" + ONEPASSWORD_HOW
        )
    return _from_csv(text, label)


def _from_zip(raw: bytes, label: str) -> Vault:
    archive = open_zip(raw, label, "1Password", ONEPASSWORD_HOW)
    names = archive.namelist()
    data_name = _find(names, "export.data")
    attr_name = _find(names, "export.attributes")
    if data_name is None:
        raise ExportError(
            f"{label} is a ZIP but it has no export.data file, so it is not a 1Password .1pux export.\n\n"
            + ONEPASSWORD_HOW
        )
    attrs: dict = {}
    if attr_name:
        try:
            attrs = json.loads(decode_text(archive.read(attr_name), label))
        except (json.JSONDecodeError, ExportError):
            attrs = {}
    if attrs.get("encrypted") is True:
        raise ExportError(refused_encrypted("1Password", ONEPASSWORD_HOW))
    description = str(attrs.get("description") or "")
    blob = archive.read(data_name)
    try:
        text = decode_text(blob, f"{label} (export.data)")
        data = json.loads(text)
    except (ExportError, json.JSONDecodeError) as exc:
        raise ExportError(refused_encrypted("1Password", ONEPASSWORD_HOW)) from exc
    if not isinstance(data, dict) or "accounts" not in data:
        if "unencrypted" not in description.lower():
            raise ExportError(refused_encrypted("1Password", ONEPASSWORD_HOW))
        raise ExportError(f"{label} does not contain 1Password accounts.\n\n" + ONEPASSWORD_HOW)
    return _from_export_data(data, label)


def _find(names: list[str], suffix: str) -> str | None:
    for name in names:
        if name.endswith(suffix):
            return name
    return None


def _from_export_data(data: dict, label: str) -> Vault:
    accounts = data.get("accounts")
    if not isinstance(accounts, list):
        raise ExportError(f"{label} has no 1Password accounts.\n\n" + ONEPASSWORD_HOW)
    builder = VaultBuilder("1Password")
    several = len([account for account in accounts if isinstance(account, dict)]) > 1
    for account in accounts:
        if not isinstance(account, dict):
            continue
        account_name = as_prose((account.get("attrs") or {}).get("name") or (account.get("attrs") or {}).get("accountName"))
        for vault in account.get("vaults") or []:
            if not isinstance(vault, dict):
                continue
            vault_name = as_prose((vault.get("attrs") or {}).get("name")) or "Vault"
            folder_name = f"{account_name} / {vault_name}" if several and account_name else vault_name
            for raw in vault.get("items") or []:
                if isinstance(raw, dict):
                    builder.add(_item(builder, raw, folder_name))
    if not builder.vault.items:
        raise ExportError(f"{label} is a 1Password export but it has no items.")
    return builder.vault


def _item(builder: VaultBuilder, raw: dict, folder_name: str) -> Item:
    overview = raw.get("overview") if isinstance(raw.get("overview"), dict) else {}
    details = raw.get("details") if isinstance(raw.get("details"), dict) else {}
    category = _CATEGORIES.get(str(raw.get("categoryUuid") or ""), "login")
    title = as_prose(overview.get("title")) or "(no name)"
    notes = as_prose(details.get("notesPlain") or details.get("notes"))
    state = str(raw.get("state") or "").lower()
    deleted = state in {"deleted", "trashed"}
    folder_id = builder.folder_id(folder_name)
    username = password = totp = None
    uris = _urls(overview)
    card_number = card_holder = card_code = card_brand = None
    exp_month = exp_year = None
    identity = Identity()
    identity_used = False
    ssh: SshKey | None = None
    passkeys: list[str] = []
    history = _history(details.get("passwordHistory"))
    extras: list[tuple[str, object]] = []
    for field in _iter_fields(details):
        classified, label, value = _classify(field, category)
        if classified == "skip" or value in (None, "", [], {}):
            continue
        if classified == "username" and username is None:
            username = value
        elif classified == "password" and password is None:
            password = value
        elif classified == "totp" and totp is None:
            totp = _flatten(value)
        elif classified == "url":
            text = _flatten(value)
            if text and text not in uris:
                uris.append(text)
        elif classified == "ccnum":
            card_number = _flatten(value)
        elif classified == "cvv":
            card_code = _flatten(value)
        elif classified == "cardholder":
            card_holder = _flatten(value)
        elif classified == "brand":
            card_brand = _flatten(value)
        elif classified == "expiry":
            exp_month, exp_year = _expiry_parts(value)
        elif classified == "ssh":
            found = _ssh(value)
            if found:
                ssh = found
        elif classified == "passkey":
            site = _passkey_site(value)
            if site and site not in passkeys:
                passkeys.append(site)
        elif classified.startswith("id_") and _put_identity(identity, classified, value):
            identity_used = True
        else:
            shown = _flatten(value)
            if shown:
                extras.append((label or "Detail", shown))
    archived = state == "archived"
    tags = overview.get("tags") if isinstance(overview.get("tags"), list) else []
    if ssh and (ssh.private_key or ssh.public_key or ssh.fingerprint):
        item = ssh_item(
            title,
            private_key=ssh.private_key,
            public_key=ssh.public_key,
            fingerprint=ssh.fingerprint,
            notes=notes,
            folder_id=folder_id,
            deleted=deleted,
        )
        if password:
            add_field(item, "Password", password, secret=True, other=False)
    elif category == "card" or card_number:
        item = card_item(
            title,
            holder=card_holder,
            brand=card_brand,
            number=card_number,
            exp_month=exp_month,
            exp_year=exp_year,
            code=card_code,
            notes=notes,
            folder_id=folder_id,
            deleted=deleted,
        )
    elif category == "identity" or (identity_used and not password and not username):
        item = identity_item(title, identity, notes=notes, folder_id=folder_id, deleted=deleted)
    elif category in {"note", "document"} and not any((username, password, uris, totp)):
        item = note_item(title, notes, folder_id=folder_id, deleted=deleted)
    else:
        item = login_item(
            title,
            username=username,
            password=password,
            uris=uris,
            totp=totp,
            notes=notes,
            folder_id=folder_id,
            passkey_sites=passkeys,
            history=history,
            deleted=deleted,
        )
    if totp and item.login is not None and not item.login.totp:
        item.login.totp = as_prose(totp)
    elif totp and category == "card":
        add_field(item, "One-time key", totp, secret=True, other=True)
    for filename in _files(raw, details):
        add_field(item, "Attached file", f"{filename} (the file itself is not printed)", secret=False, other=True)
    if archived:
        add_field(item, "Archived", "Yes", secret=False, other=False)
    if tags:
        add_field(item, "Tags", ", ".join(str(tag) for tag in tags if str(tag).strip()), secret=False, other=False)
    for label, shown in extras:
        add_field(item, label, shown, other=True)
    return item


def _iter_fields(details: dict):
    for field in details.get("loginFields") or []:
        if isinstance(field, dict):
            yield field
    for section in details.get("sections") or []:
        if not isinstance(section, dict):
            continue
        for field in section.get("fields") or []:
            if isinstance(field, dict):
                yield field
    if details.get("password") not in (None, ""):
        yield {"designation": "password", "title": "password", "value": details.get("password")}


def _classify(field: dict, category: str) -> tuple[str, str, object]:
    value = field.get("value")
    designation = str(field.get("designation") or "").lower()
    ident = str(field.get("id") or field.get("n") or "").lower()
    title = str(field.get("title") or field.get("name") or field.get("label") or "").strip()
    label = title or humanize(ident or designation or "Detail")
    blob = f"{ident} {title} {designation}".casefold()
    if designation in {"username", "password"}:
        return designation, label, value
    if designation in {"totp", "otp"} or (isinstance(value, dict) and ("totp" in value or "otp" in value)):
        return "totp", label, value
    if isinstance(value, dict) and ("rpId" in value or "credentialId" in value):
        return "passkey", label, value
    if "passkey" in blob:
        return "passkey", label, value
    if isinstance(value, dict) and ("sshKey" in value or "privateKey" in value):
        return "ssh", label, value
    if isinstance(value, dict) and "creditCardNumber" in value or ident in {"ccnum", "cardnumber"}:
        return "ccnum", label, value
    if isinstance(value, dict) and "creditCardType" in value:
        return "brand", label, value
    if any(word in blob for word in ("one-time password", "one time password", "totp")):
        return "totp", label, value
    if title.casefold() == "password" or ident == "password":
        return "password", label, value
    if title.casefold() in {"username", "user name", "email", "email address"} and "recovery" not in blob:
        if category == "identity" and "email" in blob:
            return "id_email", label, value
        return "username", label, value
    if "card number" in blob or ident in {"ccnum", "cardnumber"}:
        return "ccnum", label, value
    if any(word in blob for word in ("cvv", "cvc", "security code", "verification number")):
        return "cvv", label, value
    if "cardholder" in blob or "name on card" in blob:
        return "cardholder", label, value
    if "expir" in blob or ident in {"expiry", "expire"}:
        return "expiry", label, value
    if category == "card" and blob.strip() in {"type", "card type", "brand"}:
        return "brand", label, value
    if category == "identity":
        mapped = _identity_code(blob)
        if mapped:
            return mapped, label, value
    if designation == "url" or title.casefold() in {"website", "url"}:
        return "url", label, value
    return "other", label, value


def _identity_code(blob: str) -> str | None:
    words = set(blob.replace("-", " ").split())
    if "first" in words and "name" in words:
        return "id_first"
    if "middle" in words and "name" in words:
        return "id_middle"
    if "last" in words and "name" in words:
        return "id_last"
    if "email" in words:
        return "id_email"
    if "phone" in words:
        return "id_phone"
    if "address" in words:
        return "id_address"
    if "city" in words:
        return "id_city"
    if words & {"state", "province"}:
        return "id_state"
    if "postal" in words or "zip" in words:
        return "id_postal"
    if "country" in words:
        return "id_country"
    if "company" in blob:
        return "id_company"
    if "passport" in blob:
        return "id_passport"
    if "licen" in blob:
        return "id_license"
    if "social security" in blob or blob.strip() in {"ssn", "tax number"}:
        return "id_ssn"
    return None


def _put_identity(identity: Identity, code: str, value: object) -> bool:
    text = _flatten(value)
    if not text:
        return False
    if code == "id_first":
        identity.first_name = text
    elif code == "id_middle":
        identity.middle_name = text
    elif code == "id_last":
        identity.last_name = text
    elif code == "id_email":
        identity.email = text
    elif code == "id_phone":
        identity.phone = text
    elif code == "id_address":
        identity.address1 = text
    elif code == "id_city":
        identity.city = text
    elif code == "id_state":
        identity.state = text
    elif code == "id_postal":
        identity.postal_code = text
    elif code == "id_country":
        identity.country = text
    elif code == "id_company":
        identity.company = text
    elif code == "id_passport":
        identity.passport_number = text
    elif code == "id_license":
        identity.license_number = text
    elif code == "id_ssn":
        identity.ssn = text
    else:
        return False
    return True


def _flatten(value: object) -> str | None:
    if isinstance(value, dict):
        if "totp" in value:
            return as_secret(value.get("totp"))
        if "otp" in value:
            return as_secret(value.get("otp"))
        if "concealed" in value:
            return as_secret(value.get("concealed"))
        if "string" in value:
            return as_secret(value.get("string"))
        if "email" in value:
            email = value.get("email")
            if isinstance(email, dict):
                return as_prose(email.get("email_address") or email.get("email"))
            return as_prose(email)
        if "url" in value and not any(key in value for key in ("string", "concealed", "totp")):
            url = value.get("url")
            if isinstance(url, str):
                return as_prose(url)
        if "creditCardNumber" in value:
            return as_secret(value.get("creditCardNumber"))
        if "creditCardType" in value:
            return as_prose(value.get("creditCardType"))
        if "monthYear" in value:
            month, year = split_expiry(value.get("monthYear"))
            if month and year:
                return f"{month} / {year}"
            return as_prose(value.get("monthYear"))
        if "date" in value:
            return unix_to_iso(value.get("date")) or as_prose(value.get("date"))
        if "phone" in value:
            return as_prose(value.get("phone"))
        if "address" in value and isinstance(value.get("address"), dict):
            return _address(value["address"])
        if "sshKey" in value or "privateKey" in value:
            return None
        parts = []
        for key, inner in value.items():
            text = _flatten(inner)
            if text:
                parts.append(text if key in {"string", "concealed"} else f"{humanize(key)}: {text}")
        return "\n".join(parts) or None
    if isinstance(value, list):
        parts = [text for text in (_flatten(item) for item in value) if text]
        return "\n".join(parts) or None
    return as_secret(value)


def _address(raw: dict) -> str | None:
    lines = []
    for key in ("street", "street1", "address1", "line1", "city", "state", "zip", "postalCode", "country"):
        text = as_prose(raw.get(key))
        if text:
            lines.append(text)
    return "\n".join(lines) or None


def _expiry_parts(value: object) -> tuple[str | None, str | None]:
    if isinstance(value, dict) and "monthYear" in value:
        return split_expiry(value.get("monthYear"))
    return split_expiry(_flatten(value))


def _ssh(value: object) -> SshKey | None:
    if not isinstance(value, dict):
        return None
    blob = value.get("sshKey") if isinstance(value.get("sshKey"), dict) else value
    if not isinstance(blob, dict):
        return None
    private = blob.get("privateKey") or blob.get("private_key")
    public = blob.get("publicKey") or blob.get("public_key")
    finger = blob.get("fingerprint") or blob.get("keyFingerprint")
    if not any((private, public, finger)):
        return None
    return SshKey(private_key=as_secret(private), public_key=as_secret(public), fingerprint=as_prose(finger))


def _passkey_site(value: object) -> str | None:
    if isinstance(value, dict):
        return as_prose(value.get("rpId") or value.get("rpName"))
    return None


def _urls(overview: dict) -> list[str]:
    found: list[str] = []
    primary = overview.get("url")
    if isinstance(primary, str) and primary.strip():
        found.append(primary.strip())
    for entry in overview.get("urls") or []:
        if isinstance(entry, str) and entry.strip() and entry.strip() not in found:
            found.append(entry.strip())
        elif isinstance(entry, dict):
            url = entry.get("url")
            if isinstance(url, str) and url.strip() and url.strip() not in found:
                found.append(url.strip())
    return found


def _history(raw: object) -> list[HistoryEntry]:
    if not isinstance(raw, list):
        return []
    found: list[HistoryEntry] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        password = _flatten(entry.get("value") if "value" in entry else entry.get("password"))
        if not password:
            continue
        when = unix_to_iso(entry.get("time") or entry.get("lastUsed"))
        found.append(HistoryEntry(password=password, last_used=when))
    return found


def _files(raw: dict, details: dict) -> list[str]:
    names: list[str] = []
    file_obj = raw.get("file")
    if isinstance(file_obj, dict):
        path = file_obj.get("path") or (file_obj.get("attrs") or {}).get("name")
        if path:
            names.append(str(path).rsplit("/", 1)[-1])
    docs = details.get("documentAttributes")
    if isinstance(docs, dict):
        filename = docs.get("fileName") or docs.get("filename")
        if filename:
            names.append(str(filename))
    return names


def _from_csv(text: str, label: str) -> Vault:
    headers, rows = read_csv(text, label)
    found = header_set(headers)
    modern = {"title", "username", "password"} <= found and ({"favorite", "archived", "tags", "otpauth"} & found)
    older = found == {"title", "notes", "username", "password", "url"} or found == {"title", "note", "username", "password", "url"}
    if not modern and not older and not ({"title", "url", "username", "password"} <= found and "favorite" in found):
        raise ExportError(
            f"{label} does not look like a 1Password CSV.\n"
            "1Password 8 uses Title, Url, Username, Password, OTPAuth, Favorite, Archived, Tags, Notes.\n"
            "CSV only includes logins. Use a .1pux export for cards, notes, and identities.\n\n"
            + ONEPASSWORD_HOW
        )
    builder = VaultBuilder("1Password")
    known = {"title", "url", "website", "username", "password", "otpauth", "favorite", "archived", "tags", "notes", "note"}
    for row in rows:
        url = cell(row, "url", "website")
        item = login_item(
            cell(row, "title"),
            username=cell(row, "username"),
            password=cell(row, "password"),
            uris=[url] if url else [],
            totp=cell(row, "otpauth"),
            notes=cell(row, "notes", "note"),
        )
        if truthy_row(cell(row, "archived")):
            add_field(item, "Archived", "Yes", secret=False, other=False)
        tags = split_list(cell(row, "tags"))
        if tags:
            add_field(item, "Tags", ", ".join(tags), secret=False, other=False)
        for key, value in row.items():
            if key in known or not value.strip():
                continue
            add_field(item, humanize(key), value, other=True)
        builder.add(item)
    if not builder.vault.items:
        raise ExportError(f"{label} has a 1Password header but no logins.")
    return builder.vault


def truthy_row(value: str | None) -> bool:
    if not value:
        return False
    return value.strip().lower() in {"1", "true", "yes", "y"}
