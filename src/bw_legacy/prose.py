"""Plain-English pages for someone who may never have used a password manager."""

from __future__ import annotations

from bw_legacy.sources import phrase


def cover_intro(sources: list[str] | None = None) -> str:
    names = [name for name in (sources or ["Bitwarden"]) if name] or ["Bitwarden"]
    product = phrase(names)
    if names == ["Bitwarden"]:
        closing = (
            "You can use this paper without opening the Bitwarden program. Bitwarden's "
            "own master password is not in the list. Write it in the box if it should "
            "be kept with this envelope."
        )
    elif len(names) == 1:
        closing = (
            f"These accounts were copied from {product}. You can use this paper without "
            f"opening {product}. The password that unlocks it is not in the list. Write "
            "it in the box if it should be kept with this envelope."
        )
    else:
        closing = (
            f"These accounts were copied from {product}. You can use this paper without "
            "opening those programs. The passwords that unlock them are not in the list. "
            "Write them in the box if they should be kept with this envelope."
        )
    return (
        "This envelope is for my family or my executor. Please open it when I have "
        "died, or if I can no longer look after my own accounts.\n\n"
        "Each short block inside is one saved login, note, card, or identity. "
        "Lines that were empty have been left out. The next page explains how to "
        "read a password, and how a one-time code works.\n\n"
        + closing
    )


def cover_keep() -> str:
    return (
        "Keep this paper with the will, or in a locked drawer. Do not photograph "
        "the pages, email them, or put them in an online drive. A shared printer "
        "can keep a copy of what it prints, so use a home printer if you can. "
        "When a password changes, print a fresh copy and shred the old one. "
        "Nothing in this document was sent over the internet."
    )


def master_password_help() -> str:
    return (
        "The master password opens the Bitwarden program. It is not saved inside "
        "the vault, so it is not printed below. Write it here in pen if your family "
        "should be able to open Bitwarden itself. They can still use the printed "
        "passwords without it."
    )


def other_notes_help() -> str:
    return (
        "Anything else that should sit with this envelope: the solicitor, the "
        "executor, where the will is, where the computer is, and who can help."
    )


def howto_sections(sources: list[str] | None = None) -> list[tuple[str, str]]:
    names = [name for name in (sources or ["Bitwarden"]) if name] or ["Bitwarden"]
    product = phrase(names)
    if names == ["Bitwarden"]:
        origin = (
            "The program used here is called Bitwarden. This is a paper copy of what "
            "it stored. You do not have to be good with computers. Take one line at a "
            "time. You do not have to open Bitwarden first."
        )
    elif len(names) == 1:
        origin = (
            f"The accounts in this paper were copied from {product}. You do not have "
            "to be good with computers. Take one line at a time. You do not have to "
            f"open {product} first."
        )
    else:
        origin = (
            f"The accounts in this paper were copied from {product}. You do not have "
            "to be good with computers. Take one line at a time. You do not have to "
            "open those programs first."
        )
    return [
        (
            "What this paper is",
            "A password manager is a program that remembers logins for websites, "
            "email, banking, and so on. " + origin,
        ),
        (
            "Find the account",
            "Look up the name in the index, then turn to that page. Accounts are "
            "grouped (Banking, Email, and so on). Inside each group the names are "
            "in alphabetical order.",
        ),
        (
            "What the lines mean",
            "Website — the address of the site, in bold, such as mail.example. "
            "Type it into the address bar at the top of the browser (Chrome, Safari, "
            "Firefox, or Edge). Check the spelling before you type a password.\n\n"
            "Username — what the site asks for first. It is often an email address. "
            "Type it exactly.\n\n"
            "Password — the secret that goes with the username. Type it exactly. "
            "A large letter and a small letter are different: A is not a.\n\n"
            "One-time key — not the 6-digit code itself. Read the next section.\n\n"
            "Notes — something written down to help you. Read them. Empty lines "
            "were left out on purpose.",
        ),
        (
            "Typing a password exactly",
            "Passwords are printed in a typewriter font so that similar characters "
            "look different. The guide at the bottom of this section shows the ones "
            "people mix up.\n\n"
            "Some passwords are split into small groups so they are easier to read. "
            "The gaps are not part of the password. Do not type a space just because "
            "you see a gap. Type a space only when you see the space symbol. That "
            "symbol means: press the space bar.\n\n"
            "If a password continues on the next line, it is still one password. "
            "Keep typing. A line that starts with “Check:” tells you about a "
            "look-alike character, for example “character 2 is a zero”.",
        ),
        (
            "One-time codes",
            "Some sites ask for a second code after the password. It may be called "
            "a verification code, an authenticator code, or 2FA. The code changes "
            "every 30 seconds, so the code itself is not printed. The one-time key "
            "is what a phone app uses to make those codes.\n\n"
            "1. On a phone, install Google Authenticator or Microsoft Authenticator "
            "from the phone's app store.\n"
            "2. Open the app, tap the plus sign, and scan the small square printed "
            "next to the key. Or choose “Enter a setup key” and type the key. Leave "
            "the gaps out. For this key, capital letters and small letters are the same.\n"
            "3. The app then shows a 6-digit code. Type the code it is showing at "
            "that moment. If the site says the code is wrong, wait until it changes "
            "and try the new one.",
        ),
        (
            "Cards, identities, and computer keys",
            "A card is a debit or credit card: the number, the expiry, and the short "
            "security code on the back. An identity is a name, address, phone, "
            "passport, licence, or tax number that a form asks for. An SSH key is "
            "for logging into a computer. You only need that page if a technical "
            "person is helping you. Give them the page; the private key is the secret.",
        ),
        (
            "If a password does not work",
            "Check capital letters and look-alike characters, and check you are on "
            "the right website. The site may have changed the password after this "
            "paper was printed. The date on the cover is the date of this copy.",
        ),
        (
            "Looking after this paper",
            "Keep it with the will, or in a locked drawer. Do not photograph it, "
            "email it, or store it in a cloud drive. Print a new copy when passwords "
            "change, and shred the old one.",
        ),
    ]


def index_intro() -> str:
    return (
        "The number at the end of a line is the page. Names are alphabetical "
        "inside each group. “Not in a folder” is at the end."
    )


def filtered_notice() -> str:
    return (
        "This is not the whole vault. Some folders or names were left out when "
        "this copy was printed."
    )


def sample_banner() -> str:
    return "SAMPLE — every secret in this file is fictional. It is not a real vault."
