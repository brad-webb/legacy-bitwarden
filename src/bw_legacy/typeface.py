"""Bundled DejaVu fonts. Registered locally; nothing is downloaded."""

from __future__ import annotations

from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

FONT_DIR = Path(__file__).resolve().parent / "fonts"

SANS = "DejaVu"
SANS_BOLD = "DejaVu-Bold"
MONO = "DejaVuMono"

_READY = False


def register_fonts() -> None:
    global _READY
    if _READY:
        return
    regular = FONT_DIR / "DejaVuSans.ttf"
    bold = FONT_DIR / "DejaVuSans-Bold.ttf"
    mono = FONT_DIR / "DejaVuSansMono.ttf"
    missing = [path.name for path in (regular, bold, mono) if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            "Bundled fonts are missing (" + ", ".join(missing) + "). "
            "Reinstall bw-legacy-print so the DejaVu files are included."
        )
    pdfmetrics.registerFont(TTFont(SANS, str(regular)))
    pdfmetrics.registerFont(TTFont(SANS_BOLD, str(bold)))
    pdfmetrics.registerFont(TTFont(MONO, str(mono)))
    _READY = True


def text_width(text: str, font: str, size: float, char_space: float = 0) -> float:
    register_fonts()
    if not text:
        return 0.0
    width = pdfmetrics.stringWidth(text, font, size)
    if char_space and len(text) > 1:
        width += char_space * (len(text) - 1)
    return width
