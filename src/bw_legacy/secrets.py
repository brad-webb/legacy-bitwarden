"""How a secret is shown on paper.

Gaps between groups are drawn as space on the page, never inserted into
the secret. A typed space in the secret is kept and shown as a visible mark.
"""

from __future__ import annotations

import re

# Names a non-technical reader can use while they type.
AMBIGUOUS = {
    "0": "a zero",
    "O": "a capital o",
    "o": "a small o",
    "1": "a one",
    "l": "a small L",
    "I": "a capital i",
    "|": "a vertical bar",
}


def is_grouped(text: str) -> bool:
    """Group random secrets in fours. Leave passphrases as whole words."""
    if any(char.isspace() for char in text):
        return False
    if len(text) < 16:
        return False
    parts = [part for part in re.split(r"[-_./]", text) if part]
    if len(parts) >= 3:
        wordish = 0
        for part in parts:
            letters = sum(char.isalpha() for char in part)
            if letters >= 2 and letters / len(part) >= 0.6:
                wordish += 1
        # "Nbn-Router-Example-88" is still a passphrase. A trailing number is fine.
        if wordish >= 2 and wordish >= len(parts) - 1:
            return False
    return True


def char_groups(text: str, size: int = 4) -> list[str]:
    if size < 1:
        return [text]
    return [text[index : index + size] for index in range(0, len(text), size)] or [""]


def lookalike_hint(text: str, limit: int = 6) -> str | None:
    """A short typing hint for look-alikes that are actually in the secret.

    Ordinary letters such as l and o are only mentioned when the secret also
    contains the character they are confused with (1, I, 0, O). A normal
    sentence would otherwise grow a hint under every word.
    """
    present = set(text)
    interesting: set[str] = set()
    if present & {"0", "O"}:
        interesting |= present & {"0", "O", "o"}
    if present & {"1", "I", "|"}:
        interesting |= present & {"1", "I", "|", "l"}
    if not interesting:
        return None
    found = [
        (index, AMBIGUOUS[char])
        for index, char in enumerate(text, start=1)
        if char in interesting
    ]
    if not found or len(found) > limit:
        return None
    parts = [f"character {index} is {name}" for index, name in found]
    return "Check: " + "; ".join(parts) + "."
