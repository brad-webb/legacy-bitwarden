"""Names of the password managers this program can read.

Nothing here contacts those programs. The strings are only for the paper
and for the error that explains how to export again.
"""

from __future__ import annotations

# Command --format value → name printed on the cover.
FORMAT_NAMES = {
    "bitwarden": "Bitwarden",
    "1password": "1Password",
    "lastpass": "LastPass",
    "dashlane": "Dashlane",
    "keeper": "Keeper",
    "nordpass": "NordPass",
    "proton": "Proton Pass",
    "keepass": "KeePass",
    "roboform": "RoboForm",
    "enpass": "Enpass",
    "apple": "Apple Passwords",
    "safari": "Safari",
    "chrome": "Google Chrome",
    "edge": "Microsoft Edge",
    "brave": "Brave",
    "opera": "Opera",
    "vivaldi": "Vivaldi",
    "google": "Google Password Manager",
    "firefox": "Firefox",
}

CHROMIUM_FORMATS = ("chrome", "edge", "brave", "opera", "vivaldi", "google")

FORMAT_LIST = ", ".join(FORMAT_NAMES)


def phrase(names: list[str]) -> str:
    clean = [name for name in names if name]
    if not clean:
        return "a password manager"
    if len(clean) == 1:
        return clean[0]
    if len(clean) == 2:
        return f"{clean[0]} and {clean[1]}"
    return ", ".join(clean[:-1]) + ", and " + clean[-1]


def _master(product: str) -> tuple[str, str]:
    return (
        "Master password",
        f"The master password opens {product}. It is not saved with the other "
        "passwords, so it is not printed below. Write it here in pen if your family "
        f"should be able to open {product} itself. They can still use the printed "
        "passwords without it.",
    )


def _browser(product: str, synced: str) -> tuple[str, str]:
    return (
        "Computer password",
        f"{product} does not keep a separate master password in this export. "
        f"Saved passwords are unlocked with the computer's login, or with the {synced} "
        "if they were synced. Write that password here if your family should have it. "
        "They can still use the printed passwords without it.",
    )


def unlock_for(names: list[str]) -> tuple[str, str]:
    """Short title and help for the write-in box on the cover."""
    clean = [name for name in names if name] or ["Bitwarden"]
    if len(clean) > 1:
        parts = [unlock_for([name])[1] for name in clean]
        return "Master passwords", "\n\n".join(parts)
    name = clean[0]
    if name == "Bitwarden":
        return (
            "Master password",
            "The master password opens the Bitwarden program. It is not saved inside "
            "the vault, so it is not printed below. Write it here in pen if your family "
            "should be able to open Bitwarden itself. They can still use the printed "
            "passwords without it.",
        )
    if name == "1Password":
        return (
            "Account password",
            "The account password opens 1Password. Signing in on a new device also "
            "needs the Secret Key. Neither is in this list. Write them here if your "
            "family should be able to open 1Password. They can still use the printed "
            "passwords without it.",
        )
    if name == "KeePass":
        return (
            "Database password",
            "The database password opens the KeePass or KeePassXC file. It is not in "
            "this list. Write it here if your family should be able to open the database "
            "itself. They can still use the printed passwords without it.",
        )
    if name == "Apple Passwords":
        return (
            "Apple ID password",
            "These are the passwords from the Passwords app on a Mac or iPhone "
            "(iCloud Keychain). The Apple ID password, or the Mac login, is what "
            "unlocks them. It is not in this list. Write it here if your family should "
            "have it. They can still use the printed passwords without it.",
        )
    if name == "Safari":
        return (
            "Apple ID password",
            "These are the passwords Safari saved in iCloud Keychain. The Apple ID "
            "password, or the Mac login, is what unlocks them. It is not in this list. "
            "Write it here if your family should have it. They can still use the printed "
            "passwords without it.",
        )
    if name == "Firefox":
        return (
            "Primary Password",
            "Firefox may ask for a Primary Password before it shows saved logins. "
            "That password is not in this list. Write it here if one was set. If there "
            "was no Primary Password, the computer login is what protects the browser. "
            "The printed passwords can be used without either.",
        )
    if name == "Google Password Manager":
        return (
            "Computer password",
            "These passwords were saved by Google Password Manager, which is the "
            "password store in Chrome and in other Chromium browsers (Edge, Brave, "
            "Opera, and Vivaldi). The file does not say which one. There is no separate "
            "master password in the export. The computer login, or the Google account "
            "if the passwords were synced, is what unlocks them. Write that here if "
            "your family should have it.",
        )
    if name == "Google Chrome":
        return _browser("Google Chrome", "Google account")
    if name == "Microsoft Edge":
        return _browser("Microsoft Edge", "Microsoft account")
    if name == "Brave":
        return _browser("Brave", "Brave account")
    if name == "Opera":
        return _browser("Opera", "Opera account")
    if name == "Vivaldi":
        return _browser("Vivaldi", "Vivaldi account")
    if name in {"LastPass", "Dashlane", "Keeper", "NordPass", "Proton Pass", "RoboForm", "Enpass"}:
        return _master(name)
    return _master(name)
