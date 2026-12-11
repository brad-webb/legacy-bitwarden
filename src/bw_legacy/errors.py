"""Expected problems when reading an export. No network, no decryption."""

from __future__ import annotations


class ExportError(Exception):
    """The export cannot be turned into a legacy document."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


PASSWORD_PROTECTED = """\
This file is a password-protected Bitwarden export.

bw-legacy-print does not decrypt files, and it never sends them anywhere.

A legacy printout has to be made from an unencrypted export. A file that
only opens with your Bitwarden password is no use to your family unless
that password is written down as well.

Export again as plain JSON:
  • Web vault or desktop app: Settings → Export vault → File format ".json"
    (not ".json (Encrypted)").
  • Or, on this computer:
      bw export --format json --output bitwarden-export.json

That file contains every secret in plain text. After you print, delete it:
  shred -u bitwarden-export.json
"""

ACCOUNT_RESTRICTED = """\
This file is an account-restricted Bitwarden export.

Only the Bitwarden account that created it can decrypt it. After that
account is gone, this file cannot be opened. It is the wrong file to put
in a legacy envelope.

bw-legacy-print does not decrypt files and does not contact Bitwarden.

Export an unencrypted .json instead:
  • Web vault or desktop app: Settings → Export vault → File format ".json"
    (not ".json (Encrypted)").
  • Or:
      bw export --format json --output bitwarden-export.json

Then delete the unencrypted file after printing:
  shred -u bitwarden-export.json
"""

ENCRYPTED_GENERIC = """\
This file is an encrypted Bitwarden export, not a plain copy of the vault.

bw-legacy-print does not decrypt files and does not contact Bitwarden.
A legacy envelope needs the unencrypted .json export:
  • Web vault or desktop app: Settings → Export vault → File format ".json"
    (not ".json (Encrypted)").
  • Or:
      bw export --format json --output bitwarden-export.json

If the file is "account restricted", only your Bitwarden account can open
it. That will not be possible after the account is gone, so export the
unencrypted JSON instead.

After you print, delete the unencrypted file:
  shred -u bitwarden-export.json
"""

ENCRYPTED_FIELDS = """\
This file still has locked secrets in it (they start with Bitwarden's
encryption marker). It is not a plain export.

bw-legacy-print only reads an unencrypted export, and it does not contact
Bitwarden. Export again as File format ".json" (not ".json (Encrypted)").

After you print, delete the unencrypted file:
  shred -u bitwarden-export.json
"""


def refused_encrypted(product: str, how: str) -> str:
    """Plain-English refusal for a password-protected export. No decryption."""
    return (
        f"This file is an encrypted or password-protected {product} export.\n\n"
        "legacy-print does not decrypt files, and it never sends them anywhere.\n\n"
        "A legacy printout has to be made from an unencrypted export. A file that "
        "only opens with a password is no use to your family unless that password "
        "is written down as well, and this program will not ask for it.\n\n"
        f"{how.rstrip()}\n\n"
        "That unencrypted file contains every secret in plain text. After you print, delete it:\n"
        "  shred -u the-export-file\n"
    )
