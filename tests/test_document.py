"""The printed lines omit empty fields and honour the switches."""

from __future__ import annotations

import json
from pathlib import Path

from bw_legacy.document import Options, build_document
from bw_legacy.parse import load_text
from bw_legacy.secrets import char_groups, is_grouped, lookalike_hint

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "sample-bitwarden-export.json"


def _sample(options=None):
    vault = load_text(SAMPLE.read_text(encoding="utf-8"))
    return build_document(vault, options or Options())


def _entry(document, name):
    return next(entry for entry in document.entries if entry.name == name)


def _labels(entry):
    return [row.label for row in entry.rows if row.label]


def test_empty_fields_are_skipped():
    document = _sample()
    forum = _entry(document, "Old forum")
    assert "Username" not in _labels(forum)
    assert "Password" not in _labels(forum)
    assert "Notes" not in _labels(forum)
    assert forum.domain == ""
    assert any(row.style == "blurb" for row in forum.rows)

    bank = _entry(document, "Everyday bank")
    assert "Nickname" not in _labels(bank)
    assert "" not in _labels(bank)
    assert "Username" in _labels(bank)
    assert "Password" in _labels(bank)
    assert "PIN" in _labels(bank)
    assert "Account number" in _labels(bank)
    assert "Paperless statements" in _labels(bank)
    paperless = next(row for row in bank.rows if row.label == "Paperless statements")
    assert paperless.value == "Yes"


def test_password_history_is_off_by_default():
    hidden = _sample()
    shop = _entry(hidden, "Online shop")
    blob = " ".join(row.value for row in shop.rows)
    assert "OLD-PASSWORD-SHOULD-BE-HIDDEN-BY-DEFAULT" not in blob
    assert "fresh-cart-2026" in blob

    shown = _sample(Options(show_history=True))
    shop = _entry(shown, "Online shop")
    history = [row for row in shop.rows if row.label.startswith("Previous password")]
    assert history
    assert history[0].value == "OLD-PASSWORD-SHOULD-BE-HIDDEN-BY-DEFAULT"
    assert "3 March 2024" in history[0].label


def test_totp_and_notes_can_be_left_out():
    document = _sample(Options(show_totp=False, show_notes=False))
    email = _entry(document, "Personal email")
    assert not any(row.style == "totp" for row in email.rows)
    assert not any(row.style == "note" for row in email.rows)
    assert any(row.label == "Password" for row in email.rows)


def test_deleted_item_and_url_token_are_absent():
    document = _sample()
    names = [entry.name for entry in document.entries]
    assert "Closed streaming account" not in names
    blob = json.dumps(
        [
            {"name": entry.name, "domain": entry.domain, "path": entry.path, "rows": [row.value for row in entry.rows]}
            for entry in document.entries
        ]
    )
    assert "DELETED-ITEM-PASSWORD-SHOULD-NOT-APPEAR" not in blob
    assert "SECRETTOKEN-IN-URL" not in blob
    tax = _entry(document, "Tax office")
    assert tax.domain == "taxoffice.example"
    assert tax.path == "/login"
    assert "11111111-2222-3333-4444-555555555555" not in blob
    assert "THIS-PRIVATE-KEY-MATERIAL-MUST-NOT-BE-PRINTED" not in blob


def test_passkey_is_described_not_dumped():
    phone = _entry(_sample(), "Phone account")
    passkey = next(row for row in phone.rows if row.label == "Passkey")
    assert "cannot be typed" in passkey.value
    assert "phone-account.example" in passkey.value
    assert "THIS-PRIVATE-KEY-MATERIAL" not in passkey.value


def test_folder_order_and_filters():
    document = _sample()
    names = [group.name for group in document.groups]
    assert names[0] == "Banking"
    assert names[-1] == "Not in a folder"
    assert "Shed alarm" in [entry.name for entry in document.groups[-1].entries]

    excluded = _sample(Options(exclude_folders=["Work"], exclude_names=["temp-*", "Lounge*"]))
    kept = {entry.name for entry in excluded.entries}
    assert "Work VPN" not in kept
    assert "Lounge Wi-Fi" not in kept
    assert "Everyday bank" in kept
    assert excluded.filtered
    assert excluded.omitted_count >= 3


def test_include_folder_and_type_grouping():
    document = _sample(Options(include_folders=["Bank*"], group_by="type"))
    assert {group.name for group in document.groups} == {"Logins"}
    assert _entry(document, "Everyday bank")
    assert "Personal email" not in {entry.name for entry in document.entries}


def test_identity_card_and_ssh_rows_skip_empties():
    document = _sample()
    person = _entry(document, "Alex Example")
    assert "Company" not in _labels(person)
    address = next(row for row in person.rows if row.label == "Address")
    assert "12 Sample Street" in address.value
    assert "Parramatta NSW 2150" in address.value
    assert "Licence number" in _labels(person)
    assert "ID / tax number" in _labels(person)

    card = _entry(document, "Everyday debit")
    assert "Card number" in _labels(card)
    assert "Security code" in _labels(card)
    number = next(row for row in card.rows if row.label == "Card number")
    assert number.style == "secret"
    assert number.value == "4111111111111111"

    ssh = _entry(document, "Home server")
    assert any(row.label == "Private key" and "BEGIN OPENSSH PRIVATE KEY" in row.value for row in ssh.rows)
    assert any(row.style == "blurb" for row in ssh.rows)


def test_wifi_password_keeps_spaces_and_random_password_groups():
    wifi = _entry(_sample(), "Lounge Wi-Fi")
    password = next(row for row in wifi.rows if row.label == "Password")
    assert password.value == "blue parrot 19"
    assert not is_grouped(password.value)
    vpn = _entry(_sample(), "Work VPN")
    secret = next(row for row in vpn.rows if row.label == "Password")
    assert is_grouped(secret.value)
    assert "".join(char_groups(secret.value)) == secret.value
    hint = next(row for row in vpn.rows if row.style == "hint")
    assert "zero" in hint.value
    assert "capital o" in hint.value


def test_lookalike_hint_stays_short():
    assert lookalike_hint("a0b") == "Check: character 2 is a zero."
    assert lookalike_hint("hello") is None
    assert lookalike_hint("healthy-parrot-example") is None
    assert lookalike_hint("0O1lI|" + "0" * 6) is None


def test_passphrase_is_not_regrouped():
    assert not is_grouped("correct-horse-battery-staple")
    assert not is_grouped("Nbn-Router-Example-88")
    assert is_grouped("Q7x9mK2pL0nR8tW3!OqI1")
    assert is_grouped("4111111111111111")


def test_linked_field_shows_username():
    super_entry = _entry(_sample(), "Superannuation")
    linked = next(row for row in super_entry.rows if row.label == "Member login")
    assert linked.value == "alex@example.com"


def test_no_network_imports():
    root = Path(__file__).resolve().parents[1] / "src" / "bw_legacy"
    banned = ("requests", "httpx", "urllib.request", "http.client", "aiohttp", "socket")
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for name in banned:
            assert f"import {name}" not in text
            assert f"from {name}" not in text
