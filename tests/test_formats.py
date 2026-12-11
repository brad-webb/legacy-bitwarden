"""Each password-manager parser, including detection and encrypted refusals."""

from __future__ import annotations

import re
import subprocess
from datetime import date
from pathlib import Path

import pytest

from bw_legacy.document import Options, build_document
from bw_legacy.errors import ExportError
from bw_legacy.ingest import load_export, load_exports
from bw_legacy.models import CARD, IDENTITY, LOGIN, NOTE, SSH
from bw_legacy.pdfdoc import render_pdf

ROOT = Path(__file__).resolve().parents[1]
FORMATS = ROOT / "samples" / "formats"
BITWARDEN = ROOT / "samples" / "sample-bitwarden-export.json"
BANK_PASS = "c0astal-Lamp-1"


def _vault(name: str, fmt: str | None = None):
    return load_export(FORMATS / name, fmt=fmt)


def _item(vault, name: str):
    return next(item for item in vault.items if item.name == name and not item.deleted)


@pytest.mark.parametrize(
    ("filename", "source", "title"),
    [
        ("bitwarden.csv", "Bitwarden", "Everyday bank"),
        ("1password.1pux", "1Password", "Everyday bank"),
        ("1password.csv", "1Password", "Everyday bank"),
        ("lastpass.csv", "LastPass", "Everyday bank"),
        ("dashlane.zip", "Dashlane", "Everyday bank"),
        ("dashlane-credentials.csv", "Dashlane", "Everyday bank"),
        ("keeper.json", "Keeper", "Everyday bank"),
        ("keeper.csv", "Keeper", "Everyday bank"),
        ("nordpass.csv", "NordPass", "Everyday bank"),
        ("proton.json", "Proton Pass", "Everyday bank"),
        ("proton.csv", "Proton Pass", "Everyday bank"),
        ("proton.zip", "Proton Pass", "Everyday bank"),
        ("keepass.xml", "KeePass", "Everyday bank"),
        ("keepassxc.csv", "KeePass", "Everyday bank"),
        ("roboform.csv", "RoboForm", "Everyday bank"),
        ("enpass.json", "Enpass", "Everyday bank"),
        ("apple-passwords.csv", "Apple Passwords", "Everyday bank"),
        ("safari.csv", "Apple Passwords", "Everyday bank"),
        ("chrome.csv", "Google Password Manager", "Everyday bank"),
        ("edge.csv", "Google Password Manager", "Edge example"),
        ("brave.csv", "Google Password Manager", "Brave example"),
        ("opera.csv", "Google Password Manager", "Opera example"),
        ("vivaldi.csv", "Google Password Manager", "Vivaldi example"),
        ("firefox.csv", "Firefox", "everyday-bank.example — alex@example.com"),
    ],
)
def test_sample_is_detected_and_parsed(filename, source, title):
    vault = _vault(filename)
    assert vault.sources == [source]
    item = _item(vault, title)
    assert item.login is not None
    assert item.login.password


def test_bitwarden_json_still_loads_through_the_new_entry():
    vault = load_export(BITWARDEN)
    assert vault.sources == ["Bitwarden"]
    assert _item(vault, "Everyday bank").login.password == BANK_PASS
    assert any(item.deleted for item in vault.items)


def test_format_override_names_the_browser():
    edge = _vault("edge.csv", fmt="edge")
    assert edge.sources == ["Microsoft Edge"]
    brave = _vault("brave.csv", fmt="brave")
    assert brave.sources == ["Brave"]
    opera = _vault("opera.csv", fmt="opera")
    assert opera.sources == ["Opera"]
    vivaldi = _vault("vivaldi.csv", fmt="vivaldi")
    assert vivaldi.sources == ["Vivaldi"]
    chrome = _vault("chrome.csv", fmt="chrome")
    assert chrome.sources == ["Google Chrome"]
    safari = _vault("safari.csv", fmt="safari")
    assert safari.sources == ["Safari"]
    google = _vault("chrome.csv", fmt="google")
    assert google.sources == ["Google Password Manager"]


def test_override_rejects_the_wrong_shape():
    with pytest.raises(ExportError) as caught:
        _vault("chrome.csv", fmt="lastpass")
    assert "LastPass" in caught.value.message


@pytest.mark.parametrize(
    "filename",
    [
        "encrypted/1password-protected.1pux",
        "encrypted/keepass.kdbx",
        "encrypted/proton.pgp",
        "encrypted/proton-encrypted.zip",
        "encrypted/dashlane.dash",
        "encrypted/enpass-backup.bin",
    ],
)
def test_encrypted_files_are_refused(filename):
    with pytest.raises(ExportError) as caught:
        _vault(filename)
    message = caught.value.message.lower()
    assert "encrypt" in message or "password" in message
    assert "shred" in message
    assert "export" in message


def test_keepass_kdbx_refused_even_if_format_is_forced():
    with pytest.raises(ExportError) as caught:
        _vault("encrypted/keepass.kdbx", fmt="keepass")
    assert "xml" in caught.value.message.lower() or "csv" in caught.value.message.lower()
    assert "shred" in message_lower(caught.value.message)


def message_lower(text: str) -> str:
    return text.lower()


def test_onepassword_maps_card_identity_totp_and_other_details():
    vault = _vault("1password.1pux")
    bank = _item(vault, "Everyday bank")
    assert bank.login.username == "alex@example.com"
    assert bank.login.password == BANK_PASS
    assert "JBSWY3DPEHPK3PXP" in (bank.login.totp or "")
    assert bank.folder_id
    assert any(folder.name == "Household" for folder in vault.folders)
    assert any(field.name == "PIN" and field.value == "9031" and field.other for field in bank.fields)
    assert any(field.name == "Branch code" and field.value == "000-000" and field.other for field in bank.fields)
    assert any(field.name == "Tags" and "joint" in (field.value or "") for field in bank.fields)
    assert bank.password_history and bank.password_history[0].password == "old-coastal-lamp"
    card = _item(vault, "Everyday debit")
    assert card.type == CARD
    assert card.card.number == "4111111111111111"
    assert card.card.exp_month == "12"
    assert card.card.exp_year == "2028"
    assert card.card.code == "123"
    assert card.card.brand == "Visa"
    person = _item(vault, "Alex Example")
    assert person.type == IDENTITY
    assert person.identity.first_name == "Alex"
    assert person.identity.license_number == "EX-0000"
    assert person.identity.state == "NSW"
    note = _item(vault, "Where important papers are")
    assert note.type == NOTE
    assert "blue folder" in (note.notes or "")
    assert any(field.name == "Attached file" for field in note.fields)
    ssh = _item(vault, "Home server")
    assert ssh.type == SSH
    assert "BEGIN OPENSSH PRIVATE KEY" in (ssh.ssh_key.private_key or "")
    assert all(item.name != "Closed streaming account" or item.deleted for item in vault.items)
    document = build_document(vault, Options(prepared=date(2026, 12, 11)))
    entry = next(entry for entry in document.entries if entry.name == "Everyday bank")
    labels = [row.label for row in entry.rows]
    assert "Other details" in labels
    assert "PIN" in labels
    assert "Branch code" in labels
    assert "Closed streaming account" not in {entry.name for entry in document.entries}
    assert document.sources == ["1Password"]
    assert "1Password" in document.source_label


def test_dashlane_zip_keeps_cards_ids_notes_and_extra_usernames():
    vault = _vault("dashlane.zip")
    bank = _item(vault, "Everyday bank")
    assert any(field.name == "Username 2" and field.value == "joint@example.com" for field in bank.fields)
    assert _item(vault, "Everyday debit").type == CARD
    assert any(item.type == IDENTITY and "Alex Example" in item.name for item in vault.items if not item.deleted)
    assert _item(vault, "Where important papers are").notes.startswith("The will")
    bank_account = next(item for item in vault.items if "Household" in item.name or item.name == "Household account")
    blob = " ".join(field.value or "" for field in bank_account.fields)
    assert "001234567" in blob
    assert "000000" in blob


def test_lastpass_secure_note_becomes_a_card():
    vault = _vault("lastpass.csv")
    card = _item(vault, "Everyday debit")
    assert card.type == CARD
    assert card.card.number == "4111111111111111"
    assert any(field.other and "SAMPLE-0000" in (field.value or "") for field in card.fields)
    assert _item(vault, "Where important papers are").type == NOTE


def test_proton_skips_trash_and_hides_passkey_material():
    vault = _vault("proton.json")
    bank = _item(vault, "Everyday bank")
    assert bank.login.passkey_sites == ["everyday-bank.example"]
    assert "DO-NOT-PRINT" not in repr(bank)
    assert any(field.name == "PIN" and field.value == "9031" for field in bank.fields)
    assert all(item.deleted for item in vault.items if item.name == "Closed streaming account")
    card = _item(vault, "Everyday debit")
    assert card.card.number == "4111111111111111"
    assert card.card.brand == "Visa"


def test_keepass_history_custom_field_and_recycle_bin():
    vault = _vault("keepass.xml")
    bank = _item(vault, "Everyday bank")
    assert bank.login.password == BANK_PASS
    assert any(field.name == "PIN" and field.value == "9031" for field in bank.fields)
    assert bank.password_history[0].password == "old-coastal-lamp"
    assert any(field.name == "Tags" for field in bank.fields)
    ssh = _item(vault, "Home server")
    assert ssh.type == SSH
    assert all(item.deleted for item in vault.items if item.name == "Closed streaming account")


def test_keeper_json_totp_and_shared_folder():
    vault = _vault("keeper.json")
    bank = _item(vault, "Everyday bank")
    assert "JBSWY3DPEHPK3PXP" in (bank.login.totp or "")
    assert any(field.name == "Branch code" for field in bank.fields)
    note = _item(vault, "Where important papers are")
    assert any(folder.name == "Family / Home" for folder in vault.folders)
    assert note.folder_id


def test_enpass_and_nordpass_and_apple_totp():
    enpass = _vault("enpass.json")
    bank = _item(enpass, "Everyday bank")
    assert bank.login.totp and "JBSWY3DPEHPK3PXP" in bank.login.totp
    assert any(field.name == "Branch code" and field.other for field in bank.fields)
    assert all(item.deleted for item in enpass.items if item.name == "Closed streaming account")
    nord = _vault("nordpass.csv")
    assert _item(nord, "Everyday debit").type == CARD
    assert _item(nord, "Alex Example").type == IDENTITY
    apple = _vault("apple-passwords.csv")
    assert "JBSWY3DPEHPK3PXP" in (_item(apple, "Everyday bank").login.totp or "")


def test_firefox_keeps_the_sign_in_prompt_and_drops_the_guid():
    vault = _vault("firefox.csv")
    item = _item(vault, "everyday-bank.example — alex@example.com")
    assert item.login.password == BANK_PASS
    assert any(field.name == "Sign-in prompt" and field.value == "Sample realm" for field in item.fields)
    assert "guid-sample-not-real" not in repr(vault)


def test_roboform_second_url_is_kept():
    item = _item(_vault("roboform.csv"), "Everyday bank")
    assert BANK_PASS == item.login.password
    assert len(item.login.uris) == 2


def test_merge_deduplicates_the_same_login():
    vault = load_exports([FORMATS / "chrome.csv", FORMATS / "1password.1pux"])
    banks = [item for item in vault.items if item.name == "Everyday bank" and not item.deleted]
    assert len(banks) == 1
    assert banks[0].login.password == BANK_PASS
    assert "JBSWY3DPEHPK3PXP" in (banks[0].login.totp or "")
    assert any(field.name == "Also saved in" for field in banks[0].fields)
    assert "1Password" in vault.sources and "Google Password Manager" in vault.sources
    assert "Closed streaming account" not in {item.name for item in vault.items if not item.deleted}


def test_onepassword_pdf_names_the_program(tmp_path: Path):
    vault = _vault("1password.1pux")
    document = build_document(
        vault,
        Options(owner="Alex Example", prepared=date(2026, 12, 11), sample_banner=True),
    )
    destination = tmp_path / "onepassword.pdf"
    pages = render_pdf(document, destination)
    assert pages >= 4
    text = subprocess.check_output(["pdftotext", "-layout", str(destination), "-"], text=True)
    assert "Saved in" in text
    assert "1Password" in text
    assert "How to use this document" in text
    assert "Other details" in text
    assert "Branch code" in text
    compact = re.sub(r"\s+", "", text)
    assert "c0astal-Lamp-1" in compact or "c0astal-Lamp-1".replace("-", "") in compact
    assert "DELETED-ITEM-PASSWORD-SHOULD-NOT-APPEAR" not in text
    assert "DO-NOT-PRINT" not in text


def test_unknown_format_name():
    with pytest.raises(ExportError) as caught:
        load_export(FORMATS / "chrome.csv", fmt="no-such-manager")
    assert "unknown format" in caught.value.message.lower() or "Choose" in caught.value.message
