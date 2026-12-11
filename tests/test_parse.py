"""Parsing Bitwarden exports, including a clear refusal of encrypted files."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bw_legacy.errors import ExportError
from bw_legacy.models import CARD, IDENTITY, LOGIN, NOTE, SSH
from bw_legacy.parse import load_text

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "sample-bitwarden-export.json"
SENTINEL_ID = "11111111-2222-3333-4444-555555555555"


def test_sample_covers_every_item_type():
    vault = load_text(SAMPLE.read_text(encoding="utf-8"), label="sample")
    kinds = {item.type for item in vault.items if not item.deleted}
    assert kinds == {LOGIN, NOTE, CARD, IDENTITY, SSH}
    names = {item.name for item in vault.items if not item.deleted}
    assert "Everyday bank" in names
    assert "Home server" in names
    assert "Alex Example" in names
    assert "Everyday debit" in names
    assert "Where important papers are" in names
    assert "Closed streaming account" not in names
    bank = next(item for item in vault.items if item.name == "Everyday bank")
    assert bank.login is not None
    assert bank.login.password == "c0astal-Lamp-1"
    assert any(field.name == "PIN" and field.value == "9031" for field in bank.fields)
    assert any(field.name == "Paperless statements" and field.value == "Yes" for field in bank.fields)
    ssh = next(item for item in vault.items if item.name == "Home server")
    assert ssh.ssh_key is not None
    assert "BEGIN OPENSSH PRIVATE KEY" in ssh.ssh_key.private_key
    phone = next(item for item in vault.items if item.name == "Phone account")
    assert phone.login.passkey_sites == ["phone-account.example"]
    shop = next(item for item in vault.items if item.name == "Online shop")
    assert shop.password_history[0].password == "OLD-PASSWORD-SHOULD-BE-HIDDEN-BY-DEFAULT"


def test_internal_ids_are_not_kept_on_items():
    vault = load_text(SAMPLE.read_text(encoding="utf-8"))
    blob = repr(vault)
    assert SENTINEL_ID not in blob
    assert "2019-08-07T06:05:04.003Z" not in blob
    assert "THIS-PRIVATE-KEY-MATERIAL-MUST-NOT-BE-PRINTED" not in blob


def test_query_string_is_not_a_stored_secret_field():
    raw = {
        "encrypted": False,
        "folders": [],
        "items": [
            {
                "type": 1,
                "name": "Reset",
                "login": {
                    "username": None,
                    "password": None,
                    "totp": None,
                    "uris": [{"uri": "https://bank.example/reset?token=SECRETTOKEN"}],
                },
            }
        ],
    }
    vault = load_text(json.dumps(raw))
    assert vault.items[0].login.uris[0].endswith("SECRETTOKEN")
    # The parser keeps the raw URI so the document builder can drop the query.
    # The document test checks the token is not printed.


def test_password_protected_export_is_refused():
    payload = {
        "encrypted": True,
        "passwordProtected": True,
        "salt": "abc",
        "kdfIterations": 600000,
        "data": "2.aaaaaaaaaa|bbbbbbbbbb",
    }
    with pytest.raises(ExportError) as caught:
        load_text(json.dumps(payload))
    message = caught.value.message
    assert "password-protected" in message.lower()
    assert "unencrypted" in message.lower() or ".json" in message
    assert "shred" in message


def test_account_restricted_export_is_refused():
    payload = {
        "encrypted": True,
        "passwordProtected": False,
        "salt": "abc",
        "data": "2.aaaaaaaaaa|bbbbbbbbbb",
    }
    with pytest.raises(ExportError) as caught:
        load_text(json.dumps(payload))
    message = caught.value.message.lower()
    assert "account-restricted" in message
    assert "gone" in message
    assert "shred" in message


def test_encrypted_fields_are_refused():
    cipher = "2.aaaaaaaaaa|bbbbbbbbbbbbbbbb|cccccccccc"
    payload = {
        "folders": [],
        "items": [
            {
                "type": 1,
                "name": "Locked",
                "notes": cipher,
                "login": {"username": cipher, "password": cipher, "uris": []},
            }
        ],
    }
    with pytest.raises(ExportError) as caught:
        load_text(json.dumps(payload))
    assert "unencrypted" in caught.value.message.lower() or "locked" in caught.value.message.lower()


def test_csv_login_round_trip():
    csv_text = (
        "folder,favorite,type,name,notes,fields,reprompt,login_uri,login_username,login_password,login_totp\n"
        'Banking,0,login,Everyday,"A note","PIN: 9031\nAccount number: 55",0,'
        '"https://bank.example,https://www.bank.example",alex@example.com,secret-pass,JBSWY3DPEHPK3PXP\n'
    )
    vault = load_text(csv_text, label="export.csv")
    assert vault.folders[0].name == "Banking"
    item = vault.items[0]
    assert item.name == "Everyday"
    assert item.login.username == "alex@example.com"
    assert item.login.password == "secret-pass"
    assert item.login.totp == "JBSWY3DPEHPK3PXP"
    assert item.login.uris == ["https://bank.example", "https://www.bank.example"]
    assert any(field.name == "PIN" and field.value == "9031" for field in item.fields)
    assert item.notes == "A note"


def test_organisation_collections():
    payload = {
        "encrypted": False,
        "collections": [
            {"id": "c1", "name": "Shared finance"},
            {"id": "c2", "name": "House"},
        ],
        "items": [
            {
                "type": 1,
                "name": "Joint account",
                "collectionIds": ["c1", "c2"],
                "login": {"username": "joint", "password": "shared-secret", "uris": []},
            }
        ],
    }
    vault = load_text(json.dumps(payload))
    assert vault.kind == "organisation"
    assert [collection.name for collection in vault.collections] == ["Shared finance", "House"]
    assert vault.items[0].collection_ids == ["c1", "c2"]


def test_empty_password_is_omitted_but_space_password_is_kept():
    payload = {
        "items": [
            {"type": 1, "name": "Blank", "login": {"username": "a", "password": "", "uris": []}},
            {"type": 1, "name": "Spaces", "login": {"username": "b", "password": "  x  ", "uris": []}},
        ]
    }
    vault = load_text(json.dumps(payload))
    blank = next(item for item in vault.items if item.name == "Blank")
    spaces = next(item for item in vault.items if item.name == "Spaces")
    assert blank.login.password is None
    assert spaces.login.password == "  x  "


def test_deleted_items_are_marked():
    payload = {
        "items": [
            {"type": 2, "name": "Gone", "deletedDate": "2024-01-01T00:00:00.000Z", "notes": "secret"},
            {"type": 2, "name": "Kept", "deletedDate": None, "notes": "hello"},
        ]
    }
    vault = load_text(json.dumps(payload))
    assert [item.name for item in vault.items if not item.deleted] == ["Kept"]


def test_not_an_export():
    with pytest.raises(ExportError):
        load_text("hello this is a letter")
