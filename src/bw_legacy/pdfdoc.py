"""Compact A4 (or Letter) legacy PDF.

Fonts are bundled. No images are fetched and no network calls are made.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import segno
from reportlab.lib.colors import Color, white
from reportlab.lib.pagesizes import A4, letter
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Flowable,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Spacer,
    Table,
    TableStyle,
)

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
from bw_legacy.textutil import ellipsize, wrap_text
from bw_legacy.typeface import MONO, SANS, SANS_BOLD, register_fonts, text_width

INK = Color(0.110, 0.098, 0.082)
MUTED = Color(0.361, 0.337, 0.298)
HINT = Color(0.427, 0.298, 0.071)
NAVY = Color(0.078, 0.212, 0.361)
GREEN = Color(0.106, 0.227, 0.184)
GREEN_MID = Color(0.173, 0.361, 0.282)
RULE = Color(0.824, 0.796, 0.753)
WASH = Color(0.957, 0.941, 0.902)
WASH_EDGE = Color(0.894, 0.867, 0.816)
SPACE_BG = Color(0.937, 0.894, 0.800)
SAMPLE_BG = Color(0.957, 0.894, 0.769)
SAMPLE_INK = Color(0.416, 0.239, 0.063)

ML = 34
MR = 34
MB = 36
MT_BODY = 44
MT_COVER = 30

SECRET_SIZE = 9
SECRET_LEADING = 12
CHAR_SPACE = 0.18
GROUP_GAP = 3.6
MAX_CARD = 220


def render_pdf(document, dest) -> int:
    """Write the PDF and return the page count."""
    register_fonts()
    pagesize = A4 if document.paper != "letter" else letter
    # Two passes so the index can print page numbers. The second pass builds
    # a fresh story: ReportLab tables remember the first layout and then
    # refuse to draw.
    doc = _Template(BytesIO(), pagesize, document)
    doc.pass_number = 1
    doc.build(list(_story(document, pagesize)))
    doc.final_pages = doc.seen_pages
    final = BytesIO()
    doc.filename = final
    doc.pass_number = 2
    doc.build(list(_story(document, pagesize)))
    payload = final.getvalue()
    _write(dest, payload)
    return doc.final_pages or doc.seen_pages


def _write(dest, payload: bytes) -> None:
    if hasattr(dest, "write"):
        dest.write(payload)
        return
    path = Path(dest)
    if path.parent and not path.parent.exists():
        raise FileNotFoundError(f"Folder does not exist: {path.parent}")
    path.write_bytes(payload)


class _Template(BaseDocTemplate):
    def __init__(self, filename, pagesize, legacy):
        super().__init__(
            filename,
            pagesize=pagesize,
            title="Legacy envelope — passwords and accounts",
            author=legacy.owner or "legacy-print",
            creator="legacy-print",
            subject="Paper copy of a password manager vault",
            invariant=1,
        )
        self.legacy = legacy
        self.pass_number = 1
        self.page_map: dict[str, int] = {}
        self.seen_pages = 0
        self.final_pages = 0
        width, height = pagesize
        content_w = width - ML - MR
        cover = Frame(
            ML,
            MB,
            content_w,
            height - MT_COVER - MB,
            id="cover",
            showBoundary=0,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        body = Frame(
            ML,
            MB,
            content_w,
            height - MT_BODY - MB,
            id="body",
            showBoundary=0,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        self.addPageTemplates(
            [
                PageTemplate(id="cover", frames=[cover], onPage=self._on_cover, pagesize=pagesize),
                PageTemplate(id="body", frames=[body], onPage=self._on_body, pagesize=pagesize),
            ]
        )

    def _track(self, canvas) -> None:
        canvas._legacy = self
        self.seen_pages = max(self.seen_pages, canvas.getPageNumber())

    def _on_cover(self, canvas, _doc) -> None:
        self._track(canvas)
        self._footer(canvas)

    def _on_body(self, canvas, _doc) -> None:
        self._track(canvas)
        self._header(canvas)
        self._footer(canvas)

    def _header(self, canvas) -> None:
        width, height = self.pagesize
        canvas.saveState()
        canvas.setFillColor(GREEN)
        canvas.rect(ML, height - 30, width - ML - MR, 2.0, fill=1, stroke=0)
        canvas.setFillColor(INK)
        canvas.setFont(SANS_BOLD, 8)
        canvas.drawString(ML, height - 24, "Legacy envelope")
        canvas.setFillColor(MUTED)
        canvas.setFont(SANS, 8)
        right = self.legacy.owner or "Passwords and accounts"
        canvas.drawRightString(width - MR, height - 24, right)
        canvas.restoreState()

    def _footer(self, canvas) -> None:
        width, _height = self.pagesize
        canvas.saveState()
        canvas.setFillColor(GREEN)
        canvas.rect(ML, 30, width - ML - MR, 0.6, fill=1, stroke=0)
        canvas.setFillColor(MUTED)
        canvas.setFont(SANS, 7.5)
        left = f"Printed {self.legacy.prepared_display}   ·   Private paper — do not copy"
        canvas.drawString(ML, 18, left)
        page = canvas.getPageNumber()
        if self.pass_number >= 2 and self.final_pages:
            label = f"Page {page} of {self.final_pages}"
        else:
            label = f"Page {page}"
        canvas.drawRightString(width - MR, 18, label)
        canvas.restoreState()


def _story(document, pagesize) -> list:
    width = pagesize[0] - ML - MR
    story: list = []
    story.extend(_cover(document, width))
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())
    story.extend(_howto(document))
    story.append(PageBreak())
    story.extend(_index(document, width))
    story.append(PageBreak())
    story.extend(_entries(document, width))
    return story


def _cover(document, width) -> list:
    flows: list = [
        _Kicker("Private  ·  For the family"),
        Spacer(1, 4),
        _Title("Legacy envelope", 22),
        Spacer(1, 2),
        Prose("Passwords, accounts, and notes", font=SANS, size=12, leading=15, color=GREEN_MID),
        Spacer(1, 8),
    ]
    if document.sample_banner:
        flows.append(_Banner(sample_banner()))
        flows.append(Spacer(1, 8))
    rows = [
        ("Prepared for", document.owner or "________________________"),
        ("Printed", document.prepared_display),
        ("Saved in", document.source_label),
        ("This copy has", _counts(document)),
    ]
    flows.append(_InfoTable(rows, show_pages=True))
    if document.filtered:
        flows.append(Spacer(1, 6))
        flows.append(_Banner(filtered_notice(), warn=True))
    flows.append(Spacer(1, 8))
    flows.extend(_paragraphs(cover_intro(document.sources), size=9, leading=11.8))
    flows.append(Spacer(1, 8))
    flows.append(_WriteIn(document.unlock_title or "Master password", document.unlock_help, 5))
    flows.append(Spacer(1, 8))
    flows.append(_WriteIn("Other notes for my family", other_notes_help(), 6))
    flows.append(Spacer(1, 8))
    flows.extend(_paragraphs(cover_keep(), size=8, leading=10.4, color=MUTED))
    return flows


def _howto(document) -> list:
    flows: list = [_Title("How to use this document", 16), Spacer(1, 4)]
    for heading, body in howto_sections(document.sources):
        flows.append(_Subhead(heading))
        flows.extend(_paragraphs(body, size=8.5, leading=10.8))
        flows.append(Spacer(1, 2))
    flows.append(Spacer(1, 4))
    flows.append(_GlyphGuide())
    return flows


def _index(document, width) -> list:
    flows: list = [_Title("Index of names", 16), Spacer(1, 3)]
    flows.extend(_paragraphs(index_intro(), size=8.5, leading=11))
    flows.append(Spacer(1, 6))
    if not document.entries:
        flows.append(Prose("There are no accounts in this copy.", size=9, leading=12))
        return flows
    col = (width - 1) / 2
    for group in document.groups:
        flows.append(_Band(group.name))
        rows = []
        entries = group.entries
        for index in range(0, len(entries), 2):
            left = _IndexLine(entries[index].name, entries[index].anchor)
            if index + 1 < len(entries):
                right = _IndexLine(entries[index + 1].name, entries[index + 1].anchor)
            else:
                right = Spacer(1, 12)
            rows.append([left, right])
        table = Table(rows, colWidths=[col, col], hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (0, -1), 10),
                    ("LEFTPADDING", (1, 0), (1, -1), 8),
                    ("RIGHTPADDING", (1, 0), (1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        flows.append(table)
        flows.append(Spacer(1, 5))
    return flows


def _entries(document, width) -> list:
    if not document.groups:
        return [Prose("No accounts were included in this copy.", size=9, leading=12)]
    flows: list = []
    col_w = (width - 1) / 2
    inner = col_w - 8
    for group in document.groups:
        blocks = _blocks(group.entries, document.show_qr, col_w, inner)
        flows.extend(_place_group(group, blocks, width))
    return flows


def _blocks(entries, show_qr: bool, col_w: float, inner: float) -> list[list]:
    blocks: list[list] = []
    pending = None
    for entry in entries:
        card = _entry_flows(entry, show_qr)
        wide = _needs_width(entry) or _stack_height(card, inner) > MAX_CARD
        if wide:
            if pending is not None:
                blocks.append([_pair(pending, None, col_w)])
                pending = None
            blocks.append(card)
            continue
        if pending is None:
            pending = card
            continue
        blocks.append([_pair(pending, card, col_w)])
        pending = None
    if pending is not None:
        blocks.append([_pair(pending, None, col_w)])
    return blocks


def _place_group(group, blocks: list[list], width: float) -> list:
    del width
    if not blocks:
        return []
    band = _Band(group.name, outline_key=group.anchor, outline_title=group.name)
    placed: list = []
    first = blocks[0]
    # Do not wrap the table before the page builder does. ReportLab caches
    # that wrap, and a second wrap in a short gap at the bottom of a page
    # then refuses to draw the row.
    if len(first) == 1:
        placed.append(KeepTogether([band, first[0]]))
    else:
        placed.append(CondPageBreak(120))
        placed.append(band)
        placed.extend(first)
    for block in blocks[1:]:
        if len(block) == 1:
            placed.append(block[0])
        else:
            placed.append(CondPageBreak(78))
            placed.extend(block)
    return placed


def _pair(left: list, right: list | None, col_w: float):
    data = [[_Stack(left), _Stack(right or [])]]
    table = Table(data, colWidths=[col_w, col_w], hAlign="LEFT")
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (0, 0), 0),
        ("RIGHTPADDING", (0, 0), (0, 0), 8),
        ("LEFTPADDING", (1, 0), (1, 0), 8),
        ("RIGHTPADDING", (1, 0), (1, 0), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]
    if right:
        commands.append(("LINEAFTER", (0, 0), (0, 0), 0.35, RULE))
    table.setStyle(TableStyle(commands))
    return table


def _needs_width(entry) -> bool:
    if entry.kind == "ssh":
        return True
    for row in entry.rows:
        if row.style == "mono":
            return True
        if row.style == "note" and len(row.value) > 260:
            return True
    return False


def _stack_height(flows, width: float) -> float:
    total = 0.0
    for flow in flows:
        _w, height = flow.wrap(width, 10**6)
        total += height
    return total


def _entry_flows(entry, show_qr: bool) -> list:
    flows: list = [
        _Anchor(entry.anchor, entry.name, level=1),
        _EntryTitle(entry.name, entry.kind_label),
    ]
    if entry.domain:
        flows.append(_DomainLine(entry.domain, entry.path, entry.also_domains))
    for row in entry.rows:
        style = row.style
        if style == "text":
            flows.append(_LabeledValue(row.label, row.value))
        elif style == "mono-line":
            flows.append(_LabeledValue(row.label, row.value, value_font=MONO, value_size=7.5))
        elif style == "secret":
            label = _FieldLabel(row.label)
            label.keepWithNext = 1
            flows.append(label)
            flows.append(_SecretBlock(row.value))
        elif style == "hint":
            flows.append(Prose(row.value, font=SANS, size=7, leading=9, color=HINT))
        elif style == "totp" and row.totp is not None:
            block = _TotpBlock(row.totp, show_qr=show_qr and row.totp.otpauth is not None)
            block.keepWithNext = 0
            flows.append(block)
        elif style == "note":
            flows.append(_LabeledProse(row.label, row.value, font=SANS, size=8, leading=10.3))
        elif style == "mono":
            flows.append(
                _LabeledProse(row.label, row.value, font=MONO, size=7.2, leading=9.0, mono=True)
            )
        elif style == "blurb":
            flows.append(Prose(row.value, font=SANS, size=7.5, leading=9.6, color=MUTED))
        elif style == "section":
            flows.append(Spacer(1, 2))
            flows.append(Prose(row.label, font=SANS_BOLD, size=7.5, leading=9.5, color=NAVY))
    flows.append(_Hairline())
    return flows


def _counts(document) -> str:
    parts = [f"{count} {word}" for word, count in document.counts_by_kind()]
    if not parts:
        return "no items"
    if len(parts) == 1:
        body = parts[0]
    else:
        body = ", ".join(parts[:-1]) + " and " + parts[-1]
    groups = len(document.groups)
    if groups:
        noun = "group" if groups == 1 else "groups"
        body = f"{body}, in {groups} {noun}"
    return body


def _paragraphs(text: str, size: float, leading: float, color=INK, font=SANS) -> list:
    flows: list = []
    chunks = [chunk.strip("\n") for chunk in text.split("\n\n")]
    for chunk in chunks:
        if not chunk.strip():
            continue
        flows.append(Prose(chunk, font=font, size=size, leading=leading, color=color))
        flows.append(Spacer(1, 3))
    if flows and isinstance(flows[-1], Spacer):
        flows.pop()
    return flows


class Prose(Flowable):
    def __init__(self, text, font=SANS, size=9, leading=12, color=INK, lines=None):
        super().__init__()
        self.text = text
        self.font = font
        self.size = size
        self.leading = leading
        self.color = color
        self._fixed = lines

    def wrap(self, aw, ah):
        self.width = aw
        if self._fixed is None:
            self.lines = wrap_text(self.text, self.font, self.size, aw)
        else:
            self.lines = list(self._fixed)
        self.height = len(self.lines) * self.leading if self.lines else 0
        return aw, self.height

    def split(self, aw, ah):
        if not getattr(self, "lines", None):
            self.wrap(aw, ah)
        if self.height <= ah + 0.1:
            return [self]
        count = int(ah // self.leading)
        if count < 1:
            return []
        if count >= len(self.lines):
            return [self]
        return [
            Prose("", font=self.font, size=self.size, leading=self.leading, color=self.color, lines=self.lines[:count]),
            Prose("", font=self.font, size=self.size, leading=self.leading, color=self.color, lines=self.lines[count:]),
        ]

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(self.color)
        canvas.setFont(self.font, self.size)
        y = self.height - self.leading + (self.leading - self.size) * 0.2
        for line in self.lines:
            canvas.drawString(0, y, line)
            y -= self.leading


class _LabeledProse(Flowable):
    def __init__(self, label, text, font=SANS, size=8, leading=10.3, color=INK, mono=False, lines=None):
        super().__init__()
        self.label = label
        self.text = text
        self.font = font
        self.size = size
        self.leading = leading
        self.color = color
        self.mono = mono
        self._fixed = lines

    def _body(self, width: float) -> list[str]:
        if self._fixed is not None:
            return list(self._fixed)
        if self.mono:
            return _wrap_mono(self.text, self.font, self.size, width)
        return wrap_text(self.text, self.font, self.size, width)

    def wrap(self, aw, ah):
        self.width = aw
        self.lines = self._body(aw)
        self.label_h = 11 if self.label else 0
        self.height = self.label_h + len(self.lines) * self.leading
        return aw, self.height

    def split(self, aw, ah):
        if not getattr(self, "lines", None):
            self.wrap(aw, ah)
        if self.height <= ah + 0.1:
            return [self]
        label_h = 11 if self.label else 0
        if ah < label_h + self.leading:
            return []
        count = int((ah - label_h) // self.leading)
        if count < 1:
            return []
        if count >= len(self.lines):
            return [self]
        head = _LabeledProse(
            self.label, "", font=self.font, size=self.size, leading=self.leading,
            color=self.color, mono=self.mono, lines=self.lines[:count],
        )
        tail = _LabeledProse(
            "", "", font=self.font, size=self.size, leading=self.leading,
            color=self.color, mono=self.mono, lines=self.lines[count:],
        )
        return [head, tail]

    def draw(self):
        canvas = self.canv
        y_top = self.height
        if self.label:
            canvas.setFillColor(MUTED)
            canvas.setFont(SANS, 7)
            canvas.drawString(0, y_top - 9, self.label)
        canvas.setFillColor(self.color)
        canvas.setFont(self.font, self.size)
        y = y_top - self.label_h - self.leading + (self.leading - self.size) * 0.2
        for line in self.lines:
            canvas.drawString(0, y, line)
            y -= self.leading


class _Stack(Flowable):
    def __init__(self, flows):
        super().__init__()
        self.flows = flows
        self._heights: list[float] = []

    def wrap(self, aw, ah):
        self.width = aw
        self._heights = []
        total = 0.0
        for flow in self.flows:
            _w, height = flow.wrap(aw, 10**6)
            self._heights.append(height)
            total += height
        self.height = total
        return aw, total

    def draw(self):
        y = self.height
        for flow, height in zip(self.flows, self._heights):
            y -= height
            flow.drawOn(self.canv, 0, y)


class _Anchor(Flowable):
    def __init__(self, key: str, title: str, level: int = 1):
        super().__init__()
        self.key = key
        self.title = " ".join(title.split())[:80] or "Item"
        self.level = level

    def wrap(self, aw, ah):
        self.width = aw
        self.height = 0.2
        return aw, 0.2

    def draw(self):
        doc = getattr(self.canv, "_legacy", None)
        if doc is None:
            return
        doc.page_map[self.key] = self.canv.getPageNumber()
        if doc.pass_number < 2:
            return
        self.canv.bookmarkHorizontal(self.key, 0, 6)
        self.canv.addOutlineEntry(self.title, self.key, level=self.level, closed=0)


class _Kicker(Flowable):
    def __init__(self, text: str):
        super().__init__()
        self.text = text

    def wrap(self, aw, ah):
        self.width = aw
        self.height = 12
        return aw, 12

    def draw(self):
        self.canv.setFillColor(GREEN_MID)
        self.canv.setFont(SANS_BOLD, 8)
        self.canv.drawString(0, 2, self.text.upper())


class _Title(Flowable):
    def __init__(self, text: str, size: float):
        super().__init__()
        self.text = text
        self.size = size

    def wrap(self, aw, ah):
        self.width = aw
        self.height = self.size + 8
        return aw, self.height

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(INK)
        canvas.setFont(SANS_BOLD, self.size)
        canvas.drawString(0, 5, self.text)
        canvas.setStrokeColor(GREEN)
        canvas.setLineWidth(1.1)
        canvas.line(0, 1, min(self.width, 180 if self.size < 18 else self.width), 1)


class _Subhead(Flowable):
    def __init__(self, text: str):
        super().__init__()
        self.text = text

    def wrap(self, aw, ah):
        self.width = aw
        self.height = 15
        return aw, 15

    def draw(self):
        self.canv.setFillColor(GREEN)
        self.canv.setFont(SANS_BOLD, 10)
        self.canv.drawString(0, 3, self.text)


class _Band(Flowable):
    def __init__(self, text: str, outline_key: str = "", outline_title: str = ""):
        super().__init__()
        self.text = text
        self.outline_key = outline_key
        self.outline_title = outline_title

    def wrap(self, aw, ah):
        self.width = aw
        self.height = 20
        return aw, 20

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(GREEN)
        canvas.roundRect(0, 1, self.width, 15, 2, fill=1, stroke=0)
        canvas.setFillColor(white)
        canvas.setFont(SANS_BOLD, 8)
        canvas.drawString(7, 5, self.text.upper())
        if not self.outline_key:
            return
        doc = getattr(canvas, "_legacy", None)
        if doc is None or doc.pass_number < 2:
            return
        canvas.bookmarkHorizontal(self.outline_key, 0, 12)
        canvas.addOutlineEntry(self.outline_title or self.text, self.outline_key, level=0, closed=0)


class _Banner(Flowable):
    def __init__(self, text: str, warn: bool = False):
        super().__init__()
        self.text = text
        self.warn = warn

    def wrap(self, aw, ah):
        self.width = aw
        self.lines = wrap_text(self.text, SANS_BOLD, 8, aw - 16)
        self.height = 8 + len(self.lines) * 11
        return aw, self.height

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(SAMPLE_BG)
        canvas.roundRect(0, 0, self.width, self.height, 3, fill=1, stroke=0)
        canvas.setFillColor(SAMPLE_INK)
        canvas.setFont(SANS_BOLD, 8)
        y = self.height - 14
        for line in self.lines:
            canvas.drawString(8, y, line)
            y -= 11


class _InfoTable(Flowable):
    def __init__(self, rows: list[tuple[str, str]], show_pages: bool = False):
        super().__init__()
        self.rows = rows
        self.show_pages = show_pages

    def wrap(self, aw, ah):
        self.width = aw
        self.value_w = aw - 124
        self.wrapped = []
        height = 8
        for label, value in self.rows:
            lines = wrap_text(value, SANS_BOLD, 8.5, self.value_w) or [""]
            self.wrapped.append((label, lines))
            height += max(14, len(lines) * 11)
        if self.show_pages:
            height += 14
        self.height = height + 4
        return aw, self.height

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(WASH)
        canvas.roundRect(0, 0, self.width, self.height, 3, fill=1, stroke=0)
        y = self.height - 16
        for label, lines in self.wrapped:
            canvas.setFillColor(MUTED)
            canvas.setFont(SANS, 8)
            canvas.drawString(8, y, label)
            canvas.setFillColor(INK)
            canvas.setFont(SANS_BOLD, 8.5)
            for line in lines:
                canvas.drawString(112, y, line)
                y -= 11
            if len(lines) == 1:
                y -= 3
        if not self.show_pages:
            return
        doc = getattr(canvas, "_legacy", None)
        pages = "—"
        if doc is not None and doc.pass_number >= 2 and doc.final_pages:
            pages = str(doc.final_pages)
        canvas.setFillColor(MUTED)
        canvas.setFont(SANS, 8)
        canvas.drawString(8, y, "Pages")
        canvas.setFillColor(INK)
        canvas.setFont(SANS_BOLD, 8.5)
        canvas.drawString(112, y, pages)


class _WriteIn(Flowable):
    def __init__(self, title: str, help_text: str, lines: int):
        super().__init__()
        self.title = title
        self.help_text = help_text
        self.lines = lines
        self.line_gap = 16

    def wrap(self, aw, ah):
        self.width = aw
        self.help_lines = wrap_text(self.help_text, SANS, 7.5, aw) if self.help_text else []
        help_h = len(self.help_lines) * 9.5
        self.help_h = help_h
        self.height = 14 + help_h + 6 + self.lines * self.line_gap + 8
        return aw, self.height

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(GREEN)
        canvas.setFont(SANS_BOLD, 9)
        canvas.drawString(0, self.height - 11, self.title)
        canvas.setFillColor(MUTED)
        canvas.setFont(SANS, 7.5)
        y = self.height - 22
        for line in self.help_lines:
            canvas.drawString(0, y, line)
            y -= 9.5
        top = y - 2
        bottom = 1
        canvas.setStrokeColor(GREEN_MID)
        canvas.setLineWidth(0.9)
        canvas.roundRect(0, bottom, self.width, max(8, top - bottom), 3, fill=0, stroke=1)
        canvas.setStrokeColor(WASH_EDGE)
        canvas.setLineWidth(0.5)
        line_y = top - self.line_gap + 2
        for _ in range(self.lines):
            canvas.line(8, line_y, self.width - 8, line_y)
            line_y -= self.line_gap


class _GlyphGuide(Flowable):
    SPECIMENS = (
        ("0", "zero"),
        ("O", "capital o"),
        ("o", "small o"),
        ("1", "one"),
        ("l", "small L"),
        ("I", "capital i"),
        ("|", "a bar"),
        ("␣", "a space"),
    )

    def wrap(self, aw, ah):
        self.width = aw
        self.height = 118
        return aw, self.height

    def draw(self):
        canvas = self.canv
        canvas.setStrokeColor(GREEN_MID)
        canvas.setLineWidth(0.8)
        canvas.setFillColor(WASH)
        canvas.roundRect(0, 0, self.width, self.height, 3, fill=1, stroke=1)
        canvas.setFillColor(GREEN)
        canvas.setFont(SANS_BOLD, 8.5)
        canvas.drawString(8, self.height - 14, "Characters that look alike  —  this is the password font")
        cell = (self.width - 16) / 4
        glyph_size = 13
        for index, (glyph, meaning) in enumerate(self.SPECIMENS):
            row, col = divmod(index, 4)
            x = 8 + col * cell
            y = self.height - 36 - row * 22
            canvas.setFillColor(INK)
            canvas.setFont(MONO, glyph_size)
            canvas.drawString(x, y, glyph)
            canvas.setFillColor(MUTED)
            canvas.setFont(SANS, 7.5)
            canvas.drawString(x + 16, y + 2, meaning)
        canvas.setFillColor(INK)
        canvas.setFont(SANS, 7.5)
        canvas.drawString(8, 40, "A and a are different. So are 5 and S, and 8 and B.")
        canvas.setFont(MONO, 9)
        x = 8.0
        for index, group in enumerate(("k3$P", "0qL9", "!m2x")):
            if index:
                x += 7
            canvas.setFillColor(INK)
            canvas.drawString(x, 26, group)
            x += text_width(group, MONO, 9)
        canvas.setFont(SANS, 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(x + 10, 27, "is typed k3$P0qL9!m2x — the gaps are not typed.")
        canvas.setFillColor(INK)
        canvas.setFont(MONO, 9)
        canvas.drawString(8, 10, "correct-horse")
        canvas.setFont(SANS, 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(108, 11, "is typed with the hyphen, and with no extra spaces.")


class _IndexLine(Flowable):
    def __init__(self, name: str, anchor: str):
        super().__init__()
        self.name = name
        self.anchor = anchor

    def wrap(self, aw, ah):
        self.width = aw
        self.height = 12
        return aw, 12

    def draw(self):
        canvas = self.canv
        doc = getattr(canvas, "_legacy", None)
        page = ""
        if doc is not None:
            number = doc.page_map.get(self.anchor)
            if number:
                page = str(number)
        page_w = text_width(page or "00", SANS, 8)
        name = ellipsize(self.name, SANS, 8, max(10, self.width - page_w - 10))
        canvas.setFillColor(INK)
        canvas.setFont(SANS, 8)
        canvas.drawString(0, 2, name)
        name_w = text_width(name, SANS, 8)
        if page:
            canvas.setStrokeColor(RULE)
            canvas.setDash(0.4, 1.8)
            canvas.setLineWidth(0.6)
            canvas.line(name_w + 3, 4, self.width - page_w - 3, 4)
            canvas.setDash()
            canvas.setFillColor(INK)
            canvas.drawRightString(self.width, 2, page)


class _EntryTitle(Flowable):
    def __init__(self, name: str, kind: str):
        super().__init__()
        self.name = name
        self.kind = kind

    def wrap(self, aw, ah):
        self.width = aw
        self.height = 14
        return aw, 14

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(GREEN)
        canvas.rect(0, 2, 3, 10, fill=1, stroke=0)
        canvas.setFont(SANS, 7)
        kind_w = text_width(self.kind, SANS, 7)
        name = ellipsize(self.name, SANS_BOLD, 9, max(20, self.width - kind_w - 14))
        canvas.setFillColor(INK)
        canvas.setFont(SANS_BOLD, 9)
        canvas.drawString(7, 3.5, name)
        canvas.setFillColor(MUTED)
        canvas.setFont(SANS, 7)
        canvas.drawRightString(self.width, 4, self.kind)


class _DomainLine(Flowable):
    def __init__(self, domain: str, path: str, extras: list[str]):
        super().__init__()
        self.domain = domain
        self.path = path
        self.extras = extras

    def wrap(self, aw, ah):
        self.width = aw
        self.extra: list[str] = []
        if self.path:
            self.extra.extend(wrap_text(self.path, SANS, 7.5, aw))
        if self.extras:
            self.extra.extend(wrap_text("Also: " + ", ".join(self.extras), SANS, 7.5, aw))
        self.height = 13 + len(self.extra) * 9
        return aw, self.height

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(NAVY)
        canvas.setFont(SANS_BOLD, 10)
        canvas.drawString(0, self.height - 11, ellipsize(self.domain, SANS_BOLD, 10, self.width))
        canvas.setFillColor(MUTED)
        canvas.setFont(SANS, 7.5)
        y = self.height - 21
        for line in self.extra:
            canvas.drawString(0, y, line)
            y -= 9


class _FieldLabel(Flowable):
    def __init__(self, text: str):
        super().__init__()
        self.text = text

    def wrap(self, aw, ah):
        self.width = aw
        self.lines = wrap_text(self.text, SANS, 7, aw) or [""]
        self.height = len(self.lines) * 9
        return aw, self.height

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(MUTED)
        canvas.setFont(SANS, 7)
        y = self.height - 8
        for line in self.lines:
            canvas.drawString(0, y, line)
            y -= 9


class _LabeledValue(Flowable):
    def __init__(self, label: str, value: str, value_font=SANS, value_size: float = 8.5):
        super().__init__()
        self.label = label
        self.value = value
        self.value_font = value_font
        self.value_size = value_size

    def wrap(self, aw, ah):
        self.width = aw
        label_w = min(78, aw * 0.36)
        self.label_w = label_w
        # A label that does not fit beside the value sits above it, so "Yes"
        # is not left hanging next to a broken word.
        self.stacked = "\n" in self.value or text_width(self.label, SANS, 7.5) > label_w
        if self.stacked:
            self.label_lines = wrap_text(self.label, SANS, 7, aw)
            self.value_lines = wrap_text(self.value, self.value_font, self.value_size, aw)
            self.height = len(self.label_lines) * 9 + len(self.value_lines) * (self.value_size + 2.4) + 2
        else:
            label_w = min(78, aw * 0.36)
            self.label_lines = wrap_text(self.label, SANS, 7.5, label_w)
            self.value_lines = wrap_text(self.value, self.value_font, self.value_size, max(16, aw - label_w - 6))
            self.height = max(len(self.label_lines) * 9, len(self.value_lines) * (self.value_size + 2.6)) + 2
        return aw, self.height

    def draw(self):
        canvas = self.canv
        if self.stacked:
            canvas.setFillColor(MUTED)
            canvas.setFont(SANS, 7)
            y = self.height - 8
            for line in self.label_lines:
                canvas.drawString(0, y, line)
                y -= 9
            canvas.setFillColor(INK)
            canvas.setFont(self.value_font, self.value_size)
            for line in self.value_lines:
                canvas.drawString(0, y, line)
                y -= self.value_size + 2.4
            return
        canvas.setFillColor(MUTED)
        canvas.setFont(SANS, 7.5)
        y = self.height - 9
        for line in self.label_lines:
            canvas.drawString(0, y, line)
            y -= 9
        canvas.setFillColor(INK)
        canvas.setFont(self.value_font, self.value_size)
        y = self.height - self.value_size
        for line in self.value_lines:
            canvas.drawString(self.label_w + 4, y, line)
            y -= self.value_size + 2.6


class _SecretBlock(Flowable):
    def __init__(self, text: str):
        super().__init__()
        self.text = text

    def wrap(self, aw, ah):
        self.width = aw
        inner = max(20, aw - 8)
        self.grouped = is_grouped(self.text)
        if self.grouped:
            self.lines = _layout_groups(self.text, inner)
        else:
            self.lines = _layout_plain(self.text, inner)
        self.box_h = 5 + len(self.lines) * SECRET_LEADING + 3
        self.height = self.box_h + 2
        return aw, self.height

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(WASH)
        canvas.roundRect(0, 2, self.width, self.box_h, 2, fill=1, stroke=0)
        canvas.setFillColor(GREEN)
        canvas.rect(0, 2, 2.2, self.box_h, fill=1, stroke=0)
        y = 2 + self.box_h - 4 - SECRET_SIZE * 0.78
        if self.grouped:
            _draw_groups(canvas, self.lines, 5, y)
        else:
            _draw_plain(canvas, self.lines, 5, y)


class _TotpBlock(Flowable):
    def __init__(self, info, show_qr: bool):
        super().__init__()
        self.info = info
        self.show_qr = show_qr and bool(info.otpauth)

    def wrap(self, aw, ah):
        self.width = aw
        self.qr_size = 62 if self.show_qr else 0
        gap = 8 if self.qr_size else 0
        self.text_w = max(20, aw - self.qr_size - gap)
        self.secret_lines = _layout_groups(self.info.secret, self.text_w - 8)
        hint = "Leave out the gaps when you type it."
        if self.show_qr:
            hint = "Scan the square, or type the key and leave out the gaps."
        if self.info.kind == "steam":
            hint = ""
        self.summary_lines = wrap_text(self.info.summary, SANS, 7, self.text_w)
        self.hint_lines = wrap_text(hint, SANS, 7, self.text_w) if hint else []
        secret_h = 4 + len(self.secret_lines) * SECRET_LEADING + 2
        text_h = secret_h + len(self.summary_lines) * 9 + len(self.hint_lines) * 9 + 2
        self.secret_h = secret_h
        self.body_h = max(self.qr_size, text_h)
        self.height = 11 + self.body_h + 2
        return aw, self.height

    def draw(self):
        canvas = self.canv
        canvas.setFillColor(MUTED)
        canvas.setFont(SANS, 7)
        canvas.drawString(0, self.height - 9, "One-time key")
        top = self.height - 13
        canvas.setFillColor(WASH)
        canvas.roundRect(0, top - self.secret_h, self.text_w, self.secret_h, 2, fill=1, stroke=0)
        canvas.setFillColor(GREEN)
        canvas.rect(0, top - self.secret_h, 2.2, self.secret_h, fill=1, stroke=0)
        y = top - 3 - SECRET_SIZE * 0.78
        _draw_groups(canvas, self.secret_lines, 5, y)
        y = top - self.secret_h - 10
        canvas.setFillColor(MUTED)
        canvas.setFont(SANS, 7)
        for line in self.summary_lines + self.hint_lines:
            canvas.drawString(0, y, line)
            y -= 9
        if self.show_qr and self.info.otpauth:
            _draw_qr(canvas, self.info.otpauth, self.width - self.qr_size, top - self.qr_size, self.qr_size)


class _Hairline(Flowable):
    def wrap(self, aw, ah):
        self.width = aw
        self.height = 7
        return aw, 7

    def draw(self):
        self.canv.setStrokeColor(RULE)
        self.canv.setLineWidth(0.4)
        self.canv.line(0, 4, self.width, 4)


def _layout_groups(text: str, max_width: float) -> list[list[str]]:
    groups = char_groups(text, 4)
    lines: list[list[str]] = []
    current: list[str] = []
    used = 0.0
    for group in groups:
        group_w = text_width(group, MONO, SECRET_SIZE, CHAR_SPACE)
        extra = GROUP_GAP if current else 0
        if current and used + extra + group_w > max_width:
            lines.append(current)
            current = [group]
            used = group_w
        else:
            current.append(group)
            used += extra + group_w
    if current:
        lines.append(current)
    return lines or [[""]]


def _layout_plain(text: str, max_width: float) -> list[list[tuple[str, str]]]:
    atoms = _tokenize(text)
    lines: list[list[tuple[str, str]]] = []
    current: list[tuple[str, str]] = []
    used = 0.0

    def atom_width(atom: tuple[str, str]) -> float:
        kind, payload = atom
        if kind == "text":
            return text_width(payload, MONO, SECRET_SIZE, CHAR_SPACE)
        if kind == "space":
            return text_width("␣", MONO, SECRET_SIZE) + 1.6
        if kind == "tab":
            return text_width("[tab]", MONO, SECRET_SIZE) + 2
        return 0.0

    def flush() -> None:
        nonlocal current, used
        if current:
            lines.append(current)
        current = []
        used = 0.0

    for atom in atoms:
        if atom[0] == "break":
            flush()
            continue
        if atom[0] == "text" and atom_width(atom) > max_width:
            if current:
                flush()
            chunk = ""
            for char in atom[1]:
                trial = chunk + char
                if chunk and text_width(trial, MONO, SECRET_SIZE, CHAR_SPACE) > max_width:
                    lines.append([("text", chunk)])
                    chunk = char
                else:
                    chunk = trial
            if chunk:
                current = [("text", chunk)]
                used = atom_width(("text", chunk))
            continue
        width = atom_width(atom)
        if current and used + width > max_width:
            flush()
        current.append(atom)
        used += width
    if current:
        lines.append(current)
    return lines or [[("text", "")]]


def _tokenize(text: str) -> list[tuple[str, str]]:
    atoms: list[tuple[str, str]] = []
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            atoms.append(("text", "".join(buffer)))
            buffer.clear()

    for char in text:
        if char == " ":
            flush()
            atoms.append(("space", ""))
        elif char == "\t":
            flush()
            atoms.append(("tab", ""))
        elif char == "\n":
            flush()
            atoms.append(("break", ""))
        else:
            buffer.append(char)
    flush()
    return atoms


def _draw_groups(canvas, lines: list[list[str]], x0: float, y: float) -> None:
    canvas.saveState()
    canvas.setFillColor(INK)
    canvas.setFont(MONO, SECRET_SIZE)
    for line in lines:
        x = x0
        for index, group in enumerate(line):
            if index:
                x += GROUP_GAP
            canvas.drawString(x, y, group, charSpace=CHAR_SPACE)
            x += text_width(group, MONO, SECRET_SIZE, CHAR_SPACE)
        y -= SECRET_LEADING
    canvas.restoreState()


def _draw_plain(canvas, lines, x0: float, y: float) -> None:
    for line in lines:
        x = x0
        for kind, payload in line:
            if kind == "text":
                canvas.setFillColor(INK)
                canvas.setFont(MONO, SECRET_SIZE)
                canvas.drawString(x, y, payload, charSpace=CHAR_SPACE)
                x += text_width(payload, MONO, SECRET_SIZE, CHAR_SPACE)
            elif kind == "space":
                mark = "␣"
                width = text_width(mark, MONO, SECRET_SIZE)
                canvas.setFillColor(SPACE_BG)
                canvas.roundRect(x, y - 1.4, width + 1.2, SECRET_SIZE + 1.2, 1, fill=1, stroke=0)
                canvas.setFillColor(HINT)
                canvas.setFont(MONO, SECRET_SIZE)
                canvas.drawString(x + 0.4, y, mark)
                x += width + 1.6
            elif kind == "tab":
                mark = "[tab]"
                width = text_width(mark, MONO, SECRET_SIZE)
                canvas.setFillColor(SPACE_BG)
                canvas.roundRect(x, y - 1.4, width + 2, SECRET_SIZE + 1.2, 1, fill=1, stroke=0)
                canvas.setFillColor(HINT)
                canvas.setFont(MONO, 7)
                canvas.drawString(x + 1, y + 0.6, mark)
                x += width + 2
        y -= SECRET_LEADING


def _draw_qr(canvas, data: str, x: float, y: float, size: float) -> None:
    matrix = segno.make(data, error="m", micro=False).matrix
    modules = len(matrix)
    quiet = 2
    cell = size / (modules + quiet * 2)
    canvas.saveState()
    canvas.setFillColor(white)
    canvas.setStrokeColor(RULE)
    canvas.setLineWidth(0.4)
    canvas.rect(x, y, size, size, fill=1, stroke=1)
    canvas.setFillColor(INK)
    bleed = cell * 0.08
    for row_index, row in enumerate(matrix):
        for col_index, bit in enumerate(row):
            if not bit:
                continue
            mx = x + (col_index + quiet) * cell - bleed / 2
            my = y + size - (row_index + quiet + 1) * cell - bleed / 2
            canvas.rect(mx, my, cell + bleed, cell + bleed, fill=1, stroke=0)
    canvas.restoreState()


def _wrap_mono(text: str, font: str, size: float, max_width: float) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        if paragraph == "":
            lines.append("")
            continue
        if text_width(paragraph, font, size) <= max_width:
            lines.append(paragraph)
            continue
        chunk = ""
        for char in paragraph:
            trial = chunk + char
            if chunk and text_width(trial, font, size) > max_width:
                lines.append(chunk)
                chunk = char
            else:
                chunk = trial
        if chunk:
            lines.append(chunk)
    return lines or [""]
