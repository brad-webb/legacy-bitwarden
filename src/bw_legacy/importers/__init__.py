"""Read one unencrypted export into the shared vault model."""

from __future__ import annotations

from bw_legacy.importers.apple import load_apple, load_safari
from bw_legacy.importers.bitwarden import load_bitwarden
from bw_legacy.importers.chromium import load_brave, load_chrome, load_edge, load_google, load_opera, load_vivaldi
from bw_legacy.importers.dashlane import load_dashlane
from bw_legacy.importers.enpass import load_enpass
from bw_legacy.importers.firefox import load_firefox
from bw_legacy.importers.keeper import load_keeper
from bw_legacy.importers.keepass import load_keepass
from bw_legacy.importers.lastpass import load_lastpass
from bw_legacy.importers.nordpass import load_nordpass
from bw_legacy.importers.onepassword import load_1password
from bw_legacy.importers.proton import load_proton
from bw_legacy.importers.roboform import load_roboform
from bw_legacy.models import Vault

LOADERS = {
    "bitwarden": load_bitwarden,
    "1password": load_1password,
    "lastpass": load_lastpass,
    "dashlane": load_dashlane,
    "keeper": load_keeper,
    "nordpass": load_nordpass,
    "proton": load_proton,
    "keepass": load_keepass,
    "roboform": load_roboform,
    "enpass": load_enpass,
    "apple": load_apple,
    "safari": load_safari,
    "chrome": load_chrome,
    "edge": load_edge,
    "brave": load_brave,
    "opera": load_opera,
    "vivaldi": load_vivaldi,
    "google": load_google,
    "firefox": load_firefox,
}


def load_format(fmt: str, raw: bytes, label: str) -> Vault:
    loader = LOADERS.get(fmt)
    if loader is None:
        known = ", ".join(LOADERS)
        raise ExportError(f"Unknown format {fmt!r}. Choose one of: {known}.")
    return loader(raw, label)


# Imported lazily above would cycle. ExportError is used in load_format.
from bw_legacy.errors import ExportError  # noqa: E402
