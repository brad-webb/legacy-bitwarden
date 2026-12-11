"""Proton Pass JSON, CSV, and the unencrypted ZIP. PGP exports are refused."""

from __future__ import annotations

import json
from pathlib import Path

from bw_legacy.errors import ExportError, refused_encrypted
from bw_legacy.importers.common import (
    PROTON_HOW,
    cell,
    decode_text,
    header_set,
    is_pgp,
    open_zip,
    read_csv,
    refuse_known_container,
)
from bw_legacy.models import Identity, Item, Vault
from bw_legacy.values import as_prose, as_secret, humanize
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


def load_proton(raw: bytes, label: str) -> Vault:
    refuse_known_container(raw, label)
    if is_pgp(raw):
        raise ExportError(refused_encrypted("Proton Pass", PROTON_HOW))
    if raw.startswith(b"PK"):
        return _from_zip(raw, label)
    text = decode_text(raw, label).lstrip()
    if text[:1] in "{[":
        return _from_json(text, label)
    return _from_csv(text, label)


def _from_zip(raw: bytes, label: str) -> Vault:
    archive = open_zip(raw, label, "Proton Pass", PROTON_HOW)
    names = [info.filename for info in archive.infolist() if not info.is_dir()]
    lowered = [name.lower() for name in names]
    json_names = [name for name in names if name.lower().endswith(".json")]
    pgp = any(name.endswith(".pgp") for name in lowered)
    if pgp and not json_names:
        raise ExportError(refused_encrypted("Proton Pass", PROTON_HOW))
    if not json_names:
        csv_names = [name for name in names if name.lower().endswith(".csv")]
        if len(csv_names) == 1:
            text = decode_text(archive.read(csv_names[0]), label)
            return _from_csv(text, label)
        raise ExportError(
            f"{label} is a ZIP but it has no Proton Pass data.json.\n\n" + PROTON_HOW
        )
    json_names.sort(key=lambda name: (0 if name.lower().endswith("data.json") else 1, name))
    text = decode_text(archive.read(json_names[0]), f"{label} ({json_names[0]})")
    return _from_json(text, label)


def _from_json(text: str, label: str) -> Vault:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ExportError(f"{label} is not valid JSON ({exc.msg} on line {exc.lineno}).") from exc
    if isinstance(data, dict) and data.get("encrypted") is True:
        raise ExportError(refused_encrypted("Proton Pass", PROTON_HOW))
    vaults = _vault_list(data)
    if vaults is None:
        raise ExportError(
            f"{label} does not look like a Proton Pass JSON export.\n\n" + PROTON_HOW
        )
    builder = VaultBuilder("Proton Pass")
    for vault in vaults:
        vault_name = as_prose(vault.get("name")) or ""
        items = vault.get("items") or []
        if isinstance(items, dict):
            items = list(items.values())
        for raw in items:
            if isinstance(raw, dict):
                builder.add(_item(builder, raw, vault_name))
    if not builder.vault.items:
        raise ExportError(f"{label} has no Proton Pass items.")
    return builder.vault


def _vault_list(data: object) -> list[dict] | None:
    if isinstance(data, dict) and isinstance(data.get("vaults"), dict):
        found = []
        for value in data["vaults"].values():
            if isinstance(value, dict):
                found.append(value)
        return found or None
    if isinstance(data, dict) and isinstance(data.get("vaults"), list):
        return [vault for vault in data["vaults"] if isinstance(vault, dict)]
    if isinstance(data, list) and data and isinstance(data[0], dict) and "items" in data[0]:
        return data
    return None


def _item(builder: VaultBuilder, raw: dict, vault_name: str) -> Item | None:
    payload = raw.get("data") if isinstance(raw.get("data"), dict) else raw
    content_raw = payload.get("content")
    if isinstance(raw.get("data"), str) or (
        isinstance(content_raw, str) and len(content_raw) > 40 and " " not in content_raw[:80]
    ):
        raise ExportError(refused_encrypted("Proton Pass", PROTON_HOW))
    meta = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
    content = payload.get("content") if isinstance(payload.get("content"), dict) else {}
    kind = str(payload.get("type") or raw.get("type") or "login").lower()
    name = as_prose(meta.get("name") or raw.get("name")) or "(no name)"
    notes = as_prose(meta.get("note") or raw.get("note"))
    state = raw.get("state")
    deleted = state in (2, "2", "trashed")
    folder = builder.folder_id(vault_name)
    extras = payload.get("extraFields") or payload.get("extra_fields") or []
    if kind in {"creditcard", "credit_card", "card"}:
        month, year = split_expiry(content.get("expirationDate") or content.get("expiration_date"))
        brand = content.get("cardType") or content.get("card_type")
        if isinstance(brand, int) or (isinstance(brand, str) and brand.isdigit()):
            brand = None
        item = card_item(
            name,
            holder=content.get("cardholderName") or content.get("cardholder_name"),
            brand=brand,
            number=content.get("number"),
            exp_month=month,
            exp_year=year,
            code=content.get("verificationNumber") or content.get("verification_number"),
            notes=notes,
            folder_id=folder,
            deleted=deleted,
        )
        if content.get("pin"):
            add_field(item, "PIN", content.get("pin"), secret=True, other=True)
        used = {
            "cardholdername",
            "cardholder_name",
            "cardtype",
            "card_type",
            "number",
            "verificationnumber",
            "verification_number",
            "expirationdate",
            "expiration_date",
            "pin",
        }
        _content_rest(item, content, used)
    elif kind in {"identity"}:
        identity = Identity(
            first_name=as_prose(content.get("firstName") or content.get("first_name")),
            middle_name=as_prose(content.get("middleName") or content.get("middle_name")),
            last_name=as_prose(content.get("lastName") or content.get("last_name")),
            email=as_prose(content.get("email")),
            phone=as_prose(content.get("phoneNumber") or content.get("phone_number")),
            company=as_prose(content.get("organization") or content.get("company")),
            address1=as_prose(content.get("streetAddress") or content.get("street_address")),
            city=as_prose(content.get("city")),
            state=as_prose(content.get("stateOrProvince") or content.get("state")),
            postal_code=as_prose(content.get("zipOrPostalCode") or content.get("zip")),
            country=as_prose(content.get("countryOrRegion") or content.get("country")),
            ssn=as_secret(content.get("socialSecurityNumber") or content.get("ssn")),
            passport_number=as_secret(content.get("passportNumber")),
            license_number=as_secret(content.get("licenseNumber")),
        )
        full = as_prose(content.get("fullName") or content.get("full_name"))
        if full and not identity.first_name:
            parts = full.split()
            identity.first_name = parts[0]
            if len(parts) > 1:
                identity.last_name = " ".join(parts[1:])
        item = identity_item(name, identity, notes=notes, folder_id=folder, deleted=deleted)
        used = {
            "firstname",
            "first_name",
            "middlename",
            "middle_name",
            "lastname",
            "last_name",
            "email",
            "phonenumber",
            "phone_number",
            "organization",
            "company",
            "streetaddress",
            "street_address",
            "city",
            "stateorprovince",
            "state",
            "ziporpostalcode",
            "zip",
            "countryorregion",
            "country",
            "socialsecuritynumber",
            "ssn",
            "passportnumber",
            "licensenumber",
            "fullname",
            "full_name",
        }
        _content_rest(item, content, used)
    elif kind in {"sshkey", "ssh_key", "ssh"}:
        item = ssh_item(
            name,
            private_key=content.get("privateKey") or content.get("private_key"),
            public_key=content.get("publicKey") or content.get("public_key"),
            notes=notes,
            folder_id=folder,
            deleted=deleted,
        )
        _content_rest(item, content, {"privatekey", "private_key", "publickey", "public_key"})
    elif kind in {"note", "alias"} and not content.get("password"):
        item = note_item(name, notes, folder_id=folder, deleted=deleted)
        alias = as_prose(content.get("aliasEmail") or raw.get("aliasEmail") or content.get("email"))
        if alias:
            add_field(item, "Alias email", alias, other=True)
        _content_rest(item, content, {"aliasemail", "email"})
    elif kind == "wifi":
        item = login_item(
            name or as_prose(content.get("ssid")) or "Wi-Fi",
            username=content.get("ssid"),
            password=content.get("password"),
            notes=notes,
            folder_id=folder,
            deleted=deleted,
        )
        if content.get("security"):
            add_field(item, "Security", content.get("security"), other=True)
    else:
        urls = content.get("urls") or content.get("url") or []
        if isinstance(urls, str):
            urls = [urls]
        sites = _passkeys(content.get("passkeys") or raw.get("passkeys"))
        item = login_item(
            name,
            username=content.get("username") or content.get("itemUsername"),
            password=content.get("password"),
            uris=[str(url) for url in urls if url],
            totp=content.get("totpUri") or content.get("totp_uri"),
            notes=notes,
            folder_id=folder,
            passkey_sites=sites,
            deleted=deleted,
        )
        email = as_prose(content.get("itemEmail") or content.get("email"))
        if email and (item.login is None or email != item.login.username):
            add_field(item, "Email", email, other=True)
        _content_rest(
            item,
            content,
            {
                "username",
                "password",
                "urls",
                "url",
                "totpuri",
                "totp_uri",
                "passkeys",
                "itememail",
                "itemusername",
                "email",
            },
        )
    _extras(item, extras)
    return item


def _content_rest(item: Item, content: dict, used: set[str]) -> None:
    for key, value in content.items():
        if key.lower() in used or isinstance(value, (dict, list)) or value in (None, ""):
            continue
        add_field(item, humanize(key), value, other=True)


def _extras(item: Item, extras: object) -> None:
    if not isinstance(extras, list):
        return
    for field in extras:
        if not isinstance(field, dict):
            continue
        label = field.get("fieldName") or field.get("name") or "Detail"
        data = field.get("data") if isinstance(field.get("data"), dict) else {}
        kind = str(field.get("type") or "").lower()
        if kind == "totp":
            secret = data.get("totpUri") or data.get("content")
            if item.login is not None and not item.login.totp and secret:
                item.login.totp = as_prose(secret)
            else:
                add_field(item, label, secret, secret=True, other=True)
            continue
        value = data.get("content")
        if value is None and "timestamp" in data:
            value = data.get("timestamp")
        hidden = kind in {"hidden", "password"}
        add_field(item, label, value, secret=True if hidden else None, other=True)


def _passkeys(raw: object) -> list[str]:
    if not isinstance(raw, list):
        return []
    sites: list[str] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        site = as_prose(entry.get("rpId") or entry.get("rpName") or entry.get("userName"))
        if site and site not in sites:
            sites.append(site)
    return sites


def _from_csv(text: str, label: str) -> Vault:
    headers, rows = read_csv(text, label)
    found = header_set(headers)
    if not {"name", "url", "username", "password"} <= found or "totp" not in found:
        raise ExportError(
            f"{label} does not look like a Proton Pass CSV.\n"
            "The header includes name, url, username, password, note, and totp.\n\n" + PROTON_HOW
        )
    builder = VaultBuilder("Proton Pass")
    known = {"type", "name", "url", "email", "username", "password", "note", "totp", "createtime", "modifytime", "vault"}
    for row in rows:
        kind = (cell(row, "type") or "login").lower()
        folder = builder.folder_id(cell(row, "vault"))
        if kind in {"note", "alias"} and not cell(row, "password"):
            item = note_item(cell(row, "name"), cell(row, "note"), folder_id=folder)
        else:
            item = login_item(
                cell(row, "name"),
                username=cell(row, "username") or cell(row, "email"),
                password=cell(row, "password"),
                uris=[cell(row, "url") or ""],
                totp=cell(row, "totp"),
                notes=cell(row, "note"),
                folder_id=folder,
            )
            if cell(row, "email") and cell(row, "username"):
                add_field(item, "Email", cell(row, "email"), other=True)
        for key, value in row.items():
            if key in known or not value.strip():
                continue
            add_field(item, humanize(key), value, other=True)
        builder.add(item)
    if not builder.vault.items:
        raise ExportError(f"{label} has a Proton Pass header but no items.")
    return builder.vault
