"""Line wrapping that never drops characters."""

from __future__ import annotations

from bw_legacy.typeface import text_width


def wrap_text(text: str, font: str, size: float, max_width: float, char_space: float = 0) -> list[str]:
    """Wrap on spaces. A word longer than the line is broken by character."""
    if max_width <= 0:
        return [text] if text else []
    paragraphs = text.split("\n")
    lines: list[str] = []
    for index, paragraph in enumerate(paragraphs):
        if paragraph == "":
            lines.append("")
            continue
        lines.extend(_wrap_paragraph(paragraph, font, size, max_width, char_space))
        if index != len(paragraphs) - 1 and not lines[-1:] == [""]:
            # split already consumed the newline by iterating paragraphs
            pass
    return lines


def _wrap_paragraph(
    text: str, font: str, size: float, max_width: float, char_space: float
) -> list[str]:
    words = text.split(" ")
    lines: list[str] = []
    current = ""

    def fits(value: str) -> bool:
        return text_width(value, font, size, char_space) <= max_width

    for word in words:
        if word == "":
            # Preserve a typed space that split() turned into an empty word
            # only when it is an internal double space. Leading/trailing
            # empties come from split and would invent spaces, so skip them
            # when the current line is empty and there is nothing to join.
            if current:
                trial = current + " "
                if fits(trial):
                    current = trial
                else:
                    lines.append(current)
                    current = ""
            continue
        pieces = _break_word(word, font, size, max_width, char_space) if not fits(word) else [word]
        for piece_index, piece in enumerate(pieces):
            if piece_index > 0:
                if current:
                    lines.append(current)
                current = piece
                continue
            if not current:
                current = piece
                continue
            trial = current + " " + piece
            if fits(trial):
                current = trial
            else:
                lines.append(current)
                current = piece
    if current or not lines:
        lines.append(current)
    return lines


def _break_word(word: str, font: str, size: float, max_width: float, char_space: float) -> list[str]:
    if text_width(word, font, size, char_space) <= max_width:
        return [word]
    pieces: list[str] = []
    chunk = ""
    for char in word:
        trial = chunk + char
        if chunk and text_width(trial, font, size, char_space) > max_width:
            pieces.append(chunk)
            chunk = char
        else:
            chunk = trial
    if chunk:
        pieces.append(chunk)
    return pieces or [word]


def ellipsize(text: str, font: str, size: float, max_width: float) -> str:
    if text_width(text, font, size) <= max_width:
        return text
    ellipsis = "…"
    if text_width(ellipsis, font, size) > max_width:
        return ""
    low = 0
    high = len(text)
    best = ellipsis
    while low <= high:
        mid = (low + high) // 2
        candidate = text[:mid].rstrip() + ellipsis
        if text_width(candidate, font, size) <= max_width:
            best = candidate
            low = mid + 1
        else:
            high = mid - 1
    return best
