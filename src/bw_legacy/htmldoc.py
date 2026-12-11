"""Self-contained HTML copy of the legacy document.

The fonts are embedded so the file can be opened offline. Nothing is fetched.
"""

from __future__ import annotations

import base64
import html
from pathlib import Path

import segno

from bw_legacy.prose import (
    cover_intro,
    cover_keep,
    filtered_notice,
    howto_sections,
    index_intro,
    other_notes_help,
    sample_banner,
)
from bw_legacy.secrets import char_groups, is_grouped
from bw_legacy.typeface import FONT_DIR


def render_html(document, dest) -> None:
    page = "A4" if document.paper != "letter" else "letter"
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en-AU">',
        "<head>",
        '<meta charset="utf-8">',
        "<title>Legacy envelope — passwords and accounts</title>",
        "<style>",
        _css(page),
        "</style>",
        "</head>",
        "<body>",
        _cover(document),
        _howto(document),
        _index(document),
        _entries(document),
        "</body>",
        "</html>",
    ]
    text = "\n".join(parts)
    if hasattr(dest, "write"):
        dest.write(text)
        return
    path = Path(dest)
    path.write_text(text, encoding="utf-8")


def _css(page: str) -> str:
    return f"""
{_font_faces()}
@page {{ size: {page}; margin: 12mm; }}
* {{ box-sizing: border-box; }}
html, body {{
  margin: 0; padding: 0;
  background: #fff; color: #1c1915;
  font-family: "LegacySans", sans-serif;
  font-size: 10pt; line-height: 1.35;
}}
body {{ padding: 12mm; }}
h1 {{ font-size: 22pt; line-height: 1.1; margin: 0.1em 0 0.15em; }}
h2 {{ font-size: 15pt; margin: 1.1em 0 0.3em; color: #1b3a2f; border-bottom: 2px solid #1b3a2f; }}
h3 {{ font-size: 11pt; margin: 0.7em 0 0.2em; color: #1b3a2f; }}
.kicker {{ letter-spacing: 0.08em; font-size: 8pt; font-weight: 700; color: #2c5c48; text-transform: uppercase; }}
.banner {{ background: #f4e4c4; color: #6a3d10; font-weight: 700; padding: 6px 10px; border-radius: 4px; }}
.info {{ background: #f4f0e6; padding: 8px 12px; border-radius: 4px; }}
.info div {{ margin: 2px 0; }}
.info span {{ display: inline-block; width: 8.2em; color: #5c564c; }}
.writein {{ border: 1.5px solid #2c5c48; border-radius: 4px; min-height: 4.2em; margin: 0.3em 0 0.8em; }}
.writein.tall {{ min-height: 6.2em; }}
.guide {{ background: #f4f0e6; border: 1px solid #2c5c48; border-radius: 4px; padding: 8px 10px; }}
.glyphs {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px 8px; margin: 6px 0; }}
.glyphs b {{ font-family: "LegacyMono", monospace; font-size: 14pt; font-weight: 400; margin-right: 6px; }}
.group {{ break-inside: avoid; margin: 0.8em 0 0.2em; background: #1b3a2f; color: white; padding: 3px 8px; border-radius: 3px; font-size: 8pt; font-weight: 700; letter-spacing: 0.04em; }}
.index {{ columns: 2; column-gap: 18px; }}
.index a {{ color: inherit; text-decoration: none; display: block; padding: 1px 0; font-size: 9pt; }}
.cards {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px 16px; align-items: start; }}
.card {{ break-inside: avoid; border-bottom: 1px solid #d2cbc0; padding: 2px 0 6px; }}
.card.wide {{ grid-column: 1 / -1; }}
.card h3 {{ margin: 0; font-size: 9.5pt; color: #1c1915; }}
.kind {{ float: right; color: #5c564c; font-weight: 400; font-size: 7.5pt; }}
.domain {{ color: #14365c; font-weight: 700; font-size: 10.5pt; }}
.path, .also {{ color: #5c564c; font-size: 8pt; }}
.row {{ margin: 1px 0; font-size: 9pt; }}
.row .lab {{ color: #5c564c; font-size: 7.5pt; }}
.secret {{
  font-family: "LegacyMono", monospace; font-size: 9pt;
  background: #f4f0e6; border-left: 3px solid #1b3a2f;
  padding: 2px 4px; margin: 1px 0 3px;
}}
.grp {{ margin-right: 0.35em; }}
.sp {{ background: #efe4cc; color: #6d4c12; padding: 0 1px; }}
.hint {{ color: #6d4c12; font-size: 7.5pt; margin: 0 0 3px; }}
.note, .mono, .blurb {{ font-size: 8.5pt; white-space: pre-wrap; overflow-wrap: anywhere; }}
.mono {{ font-family: "LegacyMono", monospace; font-size: 7.5pt; }}
.blurb {{ color: #5c564c; }}
.section {{ font-weight: 700; font-size: 8pt; color: #14365c; margin: 4px 0 1px; }}
.totp {{ display: flex; gap: 8px; align-items: flex-start; }}
.qr {{ width: 68px; height: 68px; flex: 0 0 auto; }}
.muted {{ color: #5c564c; font-size: 8.5pt; }}
@media print {{
  body {{ padding: 0; }}
  a {{ text-decoration: none; }}
}}
"""


def _font_faces() -> str:
    faces = []
    for family, filename, weight in (
        ("LegacySans", "DejaVuSans.ttf", 400),
        ("LegacySans", "DejaVuSans-Bold.ttf", 700),
        ("LegacyMono", "DejaVuSansMono.ttf", 400),
    ):
        encoded = base64.b64encode((FONT_DIR / filename).read_bytes()).decode("ascii")
        faces.append(
            f'@font-face {{ font-family: "{family}"; src: url("data:font/ttf;base64,{encoded}") '
            f'format("truetype"); font-weight: {weight}; font-style: normal; }}'
        )
    return "\n".join(faces)


def _cover(document) -> str:
    owner = html.escape(document.owner) if document.owner else "________________________"
    bits = [
        '<section class="cover">',
        '<p class="kicker">Private · For the family</p>',
        "<h1>Legacy envelope</h1>",
        '<p class="muted">Passwords, accounts, and notes</p>',
    ]
    if document.sample_banner:
        bits.append(f'<p class="banner">{html.escape(sample_banner())}</p>')
    bits.append('<div class="info">')
    bits.append(f"<div><span>Prepared for</span> <b>{owner}</b></div>")
    bits.append(f"<div><span>Printed</span> <b>{html.escape(document.prepared_display)}</b></div>")
    bits.append(f"<div><span>Saved in</span> <b>{html.escape(document.source_label)}</b></div>")
    bits.append(f"<div><span>This copy has</span> <b>{html.escape(_counts(document))}</b></div>")
    bits.append("</div>")
    if document.filtered:
        bits.append(f'<p class="banner">{html.escape(filtered_notice())}</p>')
    bits.append(_paragraphs(cover_intro(document.sources)))
    bits.append(f"<h3>{html.escape(document.unlock_title or 'Master password')}</h3>")
    bits.append(f'<p class="muted">{html.escape(document.unlock_help)}</p>')
    bits.append('<div class="writein"></div>')
    bits.append("<h3>Other notes for my family</h3>")
    bits.append(f'<p class="muted">{html.escape(other_notes_help())}</p>')
    bits.append('<div class="writein tall"></div>')
    bits.append(f'<p class="muted">{html.escape(cover_keep())}</p>')
    bits.append("</section>")
    return "\n".join(bits)


def _howto(document) -> str:
    bits = ["<h2>How to use this document</h2>"]
    for heading, body in howto_sections(document.sources):
        bits.append(f"<h3>{html.escape(heading)}</h3>")
        bits.append(_paragraphs(body))
    bits.append('<div class="guide">')
    bits.append("<b>Characters that look alike — this is the password font</b>")
    bits.append('<div class="glyphs">')
    for glyph, meaning in (("0", "zero"), ("O", "capital o"), ("o", "small o"), ("1", "one"),
                           ("l", "small L"), ("I", "capital i"), ("|", "a bar"), ("␣", "a space")):
        bits.append(f"<div><b>{html.escape(glyph)}</b> {html.escape(meaning)}</div>")
    bits.append("</div>")
    bits.append("<p>A and a are different. So are 5 and S, and 8 and B.</p>")
    bits.append(
        '<p><span class="secret">k3$P<span class="grp"></span>0qL9<span class="grp"></span>!m2x</span> '
        "is typed <b>k3$P0qL9!m2x</b> — the gaps are not typed.</p>"
    )
    bits.append("<p><span class=\"secret\">correct-horse</span> is typed with the hyphen.</p>")
    bits.append("</div>")
    return "\n".join(bits)


def _index(document) -> str:
    bits = ["<h2>Index of names</h2>", f'<p class="muted">{html.escape(index_intro())} On screen, each name is a link.</p>']
    if not document.entries:
        bits.append("<p>There are no accounts in this copy.</p>")
        return "\n".join(bits)
    for group in document.groups:
        bits.append(f'<div class="group">{html.escape(group.name.upper())}</div>')
        bits.append('<div class="index">')
        for entry in group.entries:
            bits.append(f'<a href="#{html.escape(entry.anchor)}">{html.escape(entry.name)}</a>')
        bits.append("</div>")
    return "\n".join(bits)


def _entries(document) -> str:
    if not document.groups:
        return "<p>No accounts were included in this copy.</p>"
    bits = []
    for group in document.groups:
        bits.append(f'<h2 id="{html.escape(group.anchor)}">{html.escape(group.name)}</h2>')
        bits.append('<div class="cards">')
        for entry in group.entries:
            wide = entry.kind == "ssh" or any(
                row.style == "mono" or (row.style == "note" and len(row.value) > 260) for row in entry.rows
            )
            klass = "card wide" if wide else "card"
            bits.append(f'<article class="{klass}" id="{html.escape(entry.anchor)}">')
            bits.append(
                f'<h3><span class="kind">{html.escape(entry.kind_label)}</span>{html.escape(entry.name)}</h3>'
            )
            if entry.domain:
                bits.append(f'<div class="domain">{html.escape(entry.domain)}</div>')
            if entry.path:
                bits.append(f'<div class="path">{html.escape(entry.path)}</div>')
            if entry.also_domains:
                bits.append(
                    '<div class="also">Also: '
                    + html.escape(", ".join(entry.also_domains))
                    + "</div>"
                )
            for row in entry.rows:
                bits.append(_row_html(row, document.show_qr))
            bits.append("</article>")
        bits.append("</div>")
    return "\n".join(bits)


def _row_html(row, show_qr: bool) -> str:
    if row.style == "secret":
        return (
            f'<div class="lab">{html.escape(row.label)}</div>'
            f'<div class="secret">{_secret_html(row.value)}</div>'
        )
    if row.style == "hint":
        return f'<p class="hint">{html.escape(row.value)}</p>'
    if row.style == "totp" and row.totp is not None:
        return _totp_html(row.totp, show_qr)
    if row.style == "note":
        return (
            f'<div class="lab">{html.escape(row.label)}</div>'
            f'<div class="note">{html.escape(row.value)}</div>'
        )
    if row.style == "mono":
        return (
            f'<div class="lab">{html.escape(row.label)}</div>'
            f'<div class="mono">{html.escape(row.value)}</div>'
        )
    if row.style == "blurb":
        return f'<p class="blurb">{html.escape(row.value)}</p>'
    if row.style == "section":
        return f'<div class="section">{html.escape(row.label)}</div>'
    value_class = "mono" if row.style == "mono-line" else ""
    return (
        f'<div class="row"><span class="lab">{html.escape(row.label)}</span> '
        f'<span class="{value_class}">{html.escape(row.value)}</span></div>'
    )


def _secret_html(value: str) -> str:
    if is_grouped(value):
        return "".join(f'<span class="grp">{html.escape(group)}</span>' for group in char_groups(value, 4))
    parts = []
    for char in value:
        if char == " ":
            parts.append('<span class="sp">␣</span>')
        elif char == "\t":
            parts.append('<span class="sp">[tab]</span>')
        elif char == "\n":
            parts.append("<br>")
        else:
            parts.append(html.escape(char))
    return "".join(parts)


def _totp_html(info, show_qr: bool) -> str:
    groups = "".join(f'<span class="grp">{html.escape(group)}</span>' for group in char_groups(info.secret, 4))
    hint = "Leave out the gaps when you type it."
    qr = ""
    if show_qr and info.otpauth and info.kind != "steam":
        hint = "Scan the square, or type the key and leave out the gaps."
        svg = segno.make(info.otpauth, error="m").svg_inline(scale=3, omitsize=False, svgclass="qr")
        qr = svg
    steam = info.kind == "steam"
    hint_html = "" if steam else f'<div class="hint">{html.escape(hint)}</div>'
    return (
        '<div class="lab">One-time key</div>'
        '<div class="totp"><div>'
        f'<div class="secret">{groups}</div>'
        f'<div class="muted">{html.escape(info.summary)}</div>'
        f"{hint_html}</div>{qr}</div>"
    )


def _paragraphs(text: str) -> str:
    chunks = [html.escape(chunk.strip()) for chunk in text.split("\n\n") if chunk.strip()]
    return "\n".join(f"<p>{chunk.replace(chr(10), '<br>')}</p>" for chunk in chunks)


def _counts(document) -> str:
    parts = [f"{count} {word}" for word, count in document.counts_by_kind()]
    if not parts:
        return "no items"
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " and " + parts[-1]
