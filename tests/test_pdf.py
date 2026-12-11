"""The PDF is a real document: secrets are present, empty noise is not."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from bw_legacy.document import Options, build_document
from bw_legacy.htmldoc import render_html
from bw_legacy.models import LOGIN, Item, Login, Vault
from bw_legacy.parse import load_text
from bw_legacy.pdfdoc import render_pdf

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "sample-bitwarden-export.json"
ROOT = Path(__file__).resolve().parents[1]


def _pages(data: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page(?!s)", data))


def _text(path: Path) -> str:
    return subprocess.check_output(["pdftotext", "-layout", str(path), "-"], text=True)


def _contains_secret(haystack: str, secret: str) -> bool:
    pattern = r"\s*".join(re.escape(char) for char in secret)
    return re.search(pattern, haystack) is not None


def test_sample_pdf_has_the_guide_and_not_the_noise(tmp_path: Path):
    vault = load_text(SAMPLE.read_text(encoding="utf-8"))
    document = build_document(
        vault,
        Options(owner="Alex Example", prepared=__import__("datetime").date(2026, 12, 11), sample_banner=True),
    )
    destination = tmp_path / "legacy.pdf"
    pages = render_pdf(document, destination)
    assert destination.read_bytes().startswith(b"%PDF")
    assert pages == _pages(destination.read_bytes())
    assert 4 <= pages <= 20
    text = _text(destination)
    assert "How to use this document" in text
    assert "Legacy envelope" in text
    assert "Alex Example" in text
    assert "everyday-bank.example" in text
    assert _contains_secret(text, "c0astal-Lamp-1")
    compact = re.sub(r"[\s␣]+", "", text)
    assert "blueparrot19" in compact
    assert "Nbn-Router-Example-88" in compact or _contains_secret(text, "Nbn-Router-Example-88")
    assert "one-time" in text.lower() or "One-time" in text
    assert "11111111-2222-3333-4444-555555555555" not in text
    assert "2019-08-07" not in text
    assert "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee" not in text
    assert "SECRETTOKEN-IN-URL" not in text
    assert "DELETED-ITEM-PASSWORD-SHOULD-NOT-APPEAR" not in text
    assert "OLD-PASSWORD-SHOULD-BE-HIDDEN-BY-DEFAULT" not in text
    assert "THIS-PRIVATE-KEY-MATERIAL-MUST-NOT-BE-PRINTED" not in text
    assert "BEGIN OPENSSH PRIVATE KEY" in text
    # An empty custom field must not invent a line.
    assert "Nickname" not in text


def test_password_history_appears_when_asked(tmp_path: Path):
    vault = load_text(SAMPLE.read_text(encoding="utf-8"))
    document = build_document(vault, Options(show_history=True, prepared=__import__("datetime").date(2026, 12, 11)))
    destination = tmp_path / "history.pdf"
    render_pdf(document, destination)
    text = _text(destination)
    assert _contains_secret(text, "OLD-PASSWORD-SHOULD-BE-HIDDEN-BY-DEFAULT")


def test_five_hundred_logins_stay_in_the_tens_of_pages(tmp_path: Path):
    items = []
    for index in range(500):
        items.append(
            Item(
                name=f"Account {index:03d}",
                type=LOGIN,
                login=Login(
                    username=f"user{index}@example.com",
                    password="sunny-river-maple",
                    uris=[f"https://site{index}.example/login"],
                ),
            )
        )
    vault = Vault(folders=[], collections=[], items=items, kind="personal")
    document = build_document(vault, Options())
    destination = tmp_path / "many.pdf"
    pages = render_pdf(document, destination)
    assert document.item_count == 500
    # Cover, how-to, index, and the entries. "Tens of pages", not hundreds.
    assert 12 <= pages <= 40
    text = _text(destination)
    assert "Account 000" in text
    assert "Account 499" in text


def test_long_note_wraps_without_dropping_words(tmp_path: Path):
    note = "The will is in the blue folder. " * 40 + "UNIQUEWORDEND"
    item = Item(name="Papers", type=2, notes=note)
    vault = Vault(folders=[], collections=[], items=[item], kind="personal")
    document = build_document(vault)
    destination = tmp_path / "note.pdf"
    render_pdf(document, destination)
    text = _text(destination)
    assert "UNIQUEWORDEND" in text
    assert "blue folder" in text


def test_html_skips_the_same_noise(tmp_path: Path):
    vault = load_text(SAMPLE.read_text(encoding="utf-8"))
    document = build_document(vault, Options(sample_banner=True, owner="Alex Example"))
    destination = tmp_path / "legacy.html"
    render_html(document, destination)
    text = destination.read_text(encoding="utf-8")
    assert "Legacy envelope" in text
    assert "c0astal-Lamp-1" in text
    assert "11111111-2222-3333-4444-555555555555" not in text
    assert "SECRETTOKEN-IN-URL" not in text
    assert "THIS-PRIVATE-KEY-MATERIAL-MUST-NOT-BE-PRINTED" not in text
    assert "@font-face" in text
    assert "http://" not in text.split("@font-face", 1)[0]


def test_cli_refuses_encrypted_export(tmp_path: Path):
    from bw_legacy.cli import main

    source = tmp_path / "locked.json"
    source.write_text(
        '{"encrypted": true, "passwordProtected": false, "data": "2.aaaaaaaaaa|bbbbbbbbbb"}',
        encoding="utf-8",
    )
    output = tmp_path / "out.pdf"
    code = main([str(source), "-o", str(output), "--quiet"])
    assert code == 2
    assert not output.exists()
