# legacy-bitwarden

A printed list of your accounts and passwords, so your family can take care of your estate if you die. It is meant for a legacy envelope, with the will. The command is `bw-legacy-print`.

Source: https://github.com/brad-webb/legacy-bitwarden

## Why this exists

This is for the people you leave behind. When you die, someone you love has to keep the household going and sort the estate. The point is to take the worry out of the "what the hell do I do now?" moment: they get a clear, printed list of your accounts and passwords they can actually use, without needing to be good with computers.

Scott Pape, the Barefoot Investor, calls that packet of papers a Fearless Folder, and he explains it [in his own words](https://www.barefootinvestor.com/articles/im01ik1s2cg3e29mhwukabi3w7p5v4). It is a simple folder, on paper or on a computer, that holds what your family needs if you die unexpectedly: the will, powers of attorney, superannuation binding nominations, a list of bank accounts and investments, funeral wishes, a short letter, and the logins for email, bills, banking and social media. The checklist is in [*The Barefoot Investor for Families*](https://www.barefootinvestor.com/resources). This printout is the login list. It is designed to go in that folder, alongside the will and the other documents.

The printout is meant for someone who may not know much about computers: a cover page, a plain-English guide, an index of names, and then the accounts themselves. Empty fields are left out. Passwords are set in a typewriter font so that `0` and `O`, and `1`, `l` and `I`, look different. A vault of about 500 logins comes out to a few dozen A4 pages, not a binder.

## What you get

A cover, a plain-English guide, and then the accounts. These pages are from the fictional sample, printed with the sample banner. Every secret on them is made up. Click a page to open it full size. The whole printout is the [sample PDF](docs/sample-legacy.pdf) (8 A4 pages).

<table>
<tr>
<td width="50%" valign="top">
<a href="docs/images/cover.png"><img src="docs/images/cover.png" alt="Cover page of the sample legacy document, with a banner that every secret is fictional" width="380"></a><br>
<strong>Cover.</strong> Who it is for, the date, how many items, and blank boxes for the master password and any other notes.
</td>
<td width="50%" valign="top">
<a href="docs/images/how-to-use.png"><img src="docs/images/how-to-use.png" alt="How to use this document, including a guide to characters that look alike" width="380"></a><br>
<strong>How to use this document.</strong> What a username, a password, and a one-time code are, and which characters look alike.
</td>
</tr>
<tr>
<td width="50%" valign="top">
<a href="docs/images/logins.png"><img src="docs/images/logins.png" alt="Sample logins with passwords and a scannable square for a one-time key" width="380"></a><br>
<strong>Logins.</strong> Website, username, and password in a typewriter font, plus a one-time key and the square a phone can scan.
</td>
<td width="50%" valign="top">
<a href="docs/images/cards-identities-notes.png"><img src="docs/images/cards-identities-notes.png" alt="Sample identity, a made-up test card, and secure notes" width="380"></a><br>
<strong>Cards, identities, and notes.</strong> A name and address, a card, and longer notes such as where the papers are.
</td>
</tr>
</table>

## This program stays on your computer

**Nothing is sent anywhere.** `bw-legacy-print` does not open a network connection, does not phone home, and has no telemetry. It only reads the export file you name and writes the PDF (and, if you ask, an HTML file) you name.

Installing it once, with `pip`, does download two small Python libraries (`reportlab` and `segno`). After that you can unplug the network. The program itself never contacts Bitwarden or any other server, and it does not decrypt files.

The unencrypted export and the PDF are as sensitive as the paper. Treat them that way. Delete them after you have printed. See [After you print](#after-you-print).

## Install

You need Python 3.9 or newer. On a Debian or Ubuntu machine:

```bash
sudo apt install python3 python3-venv
python3 -m venv ~/.venv-bw-legacy
source ~/.venv-bw-legacy/bin/activate
pip install .
```

Check it:

```bash
bw-legacy-print --help
```

To run the tests as well:

```bash
pip install -e ".[dev]"
pytest
```

The PDF uses the DejaVu fonts, which are included in the package, so the look of `0`, `O`, `1`, `l` and `I` does not depend on what else is installed. Their licence is in `src/bw_legacy/fonts/LICENSE.txt`.

## Export the vault

The file must be an **unencrypted** export. A password-protected file, or an account-restricted file, is the wrong thing to put in an envelope: after you are gone, nobody can open it. This program refuses those files and tells you how to export again. It does not try to decrypt them.

### Web vault or the desktop app

1. Open Bitwarden and unlock it.
2. Go to **Settings → Export vault** (in the desktop app it is under **Tools → Export vault**).
3. File format: **`.json`**.
4. Do not choose `.json (Encrypted)`, “Password protected”, or “Account restricted”.
5. Confirm with your master password and download the file. It is usually named `bitwarden_export_YYYYMMDDHHMMSS.json`.

### Command line

```bash
bw export --format json --output bitwarden-export.json
```

Older versions of `bw` write to the screen instead. In that case:

```bash
bw export --format json > bitwarden-export.json
```

An organisation vault is the same idea:

```bash
bw export --format json --organizationid YOUR-ORG-ID --output org-export.json
```

A CSV export works too (`bw export --format csv`), but Bitwarden’s CSV only carries logins: name, username, password, website, notes, and custom fields. Cards, identities, and SSH keys are incomplete in CSV. Use JSON if you can.

## Print it

```bash
bw-legacy-print bitwarden-export.json -o legacy.pdf
```

That writes an A4 PDF. Add your name on the cover if you want it printed rather than handwritten:

```bash
bw-legacy-print bitwarden-export.json -o legacy.pdf --owner "Brad"
```

Other useful runs:

```bash
# Also write an HTML copy you can open in a browser, still with no network
bw-legacy-print bitwarden-export.json -o legacy.pdf --html legacy.html

# US Letter instead of A4
bw-legacy-print bitwarden-export.json -o legacy.pdf --paper letter

# Leave work accounts out, and anything whose name starts with "temp-"
bw-legacy-print bitwarden-export.json -o legacy.pdf \
  --exclude-folder "Work" \
  --exclude-name "temp-*"

# Include old passwords (off unless you ask)
bw-legacy-print bitwarden-export.json -o legacy.pdf --password-history
```

If you leave `-o` out, the PDF is named `<export>-legacy.pdf` in the current folder.

### What you can switch

| Option | Default | What it does |
| --- | --- | --- |
| `--paper a4\|letter` | `a4` | Page size |
| `--owner NAME` | blank line to write | Name on the cover |
| `--date YYYY-MM-DD` | today | Date printed on the cover, as “11 December 2026” |
| `--include-folder NAME` | all folders | Keep only matching folders. Repeat the flag. `*` is a wildcard. Matching ignores capitals. |
| `--exclude-folder NAME` | none | Leave a folder out. An item that also sits in another folder is kept. |
| `--exclude-name PATTERN` | none | Leave out items by name, for example `temp-*` |
| `--totp` / `--no-totp` | included | One-time setup keys, and the square you can scan |
| `--qr` / `--no-qr` | on | The scannable square next to a one-time key |
| `--notes` / `--no-notes` | included | Notes |
| `--password-history` | off | Previous passwords |
| `--group folder\|type\|none` | `folder` | Group by folder, by kind of item, or as one alphabetical list |
| `--sort name\|type` | `name` | Order inside each group |

Folders from a personal vault and collections from an organisation export are treated the same way. Items in the rubbish bin are skipped. Web addresses are printed without the part after `?`, because that sometimes contains a one-time code.

A login that also has a passkey gets a short note that a passkey cannot be typed. The private key material is not printed. Use the username and password, or have someone technical import the original vault.

## What the paper contains

1. **Cover.** Who it is for, the date, how many items, a box for the Bitwarden master password (it is not stored in the vault, so it cannot be printed), and a box for anything else you want to write.
2. **How to use this document.** What a password manager is, what a username, password, and website are, that letters are case-sensitive, and how a one-time key works with an authenticator app on a phone.
3. **Index of names**, with page numbers.
4. **The accounts**, alphabetical inside each folder. The website’s domain is in bold. Passwords, PINs, card numbers, and one-time keys are in DejaVu Sans Mono. Random-looking passwords are split into small groups so they are easier to read; the gaps are not part of the password. A password that contains a space shows a visible space mark. When a password has a few look-alike characters, a “Check:” line says which is which.

The bundled sample is 8 A4 pages.

## After you print

- Print at home if you can. A printer at work, in a library, or on a network can keep a copy of the job. Do not use a shared printer that stores jobs.
- The master password for Bitwarden is **not** in the export. Write it on the cover, in pen, if your family should be able to open the program itself. They can use the printed passwords without it.
- Keep the paper with your will, or in a locked drawer. Do not photograph the pages, email them, or put them in a cloud drive.
- When an important password changes, print a new copy and destroy the old one. A cross-cut shredder is better than a bin.
- Delete the unencrypted export and the PDF once the paper is in its envelope:

```bash
shred -u bitwarden-export.json legacy.pdf
```

`shred` overwrites the file and then removes it. On an SSD, or on some filesystems, that cannot promise every old copy is gone. Still delete the file, do not leave it in Downloads, and do not copy it to a backup disk or a cloud drive. The paper in the envelope is the copy you meant to keep.

## Sample

`samples/sample-bitwarden-export.json` is a fictional vault: logins, a long note, custom fields, a one-time key, a card, an identity, an SSH key, folders, and an item in the rubbish bin. Every secret in it is made up. The SSH key was generated for the sample and is not authorised anywhere. `samples/sample-legacy.pdf` is what the tool prints from it, with a banner that says so. The pages in [What you get](#what-you-get) are rendered from that printout.

```bash
bw-legacy-print samples/sample-bitwarden-export.json \
  -o samples/sample-legacy.pdf \
  --owner "Alex Example" \
  --sample-banner \
  --date 2026-12-11
```

Regenerate the JSON with `python samples/make_sample_export.py` if you want to see how it is built.

## Tests

```bash
pytest
```

The tests check parsing (including a refusal of password-protected and account-restricted exports), that empty fields are omitted, that password history stays out unless asked, and that a 500-login vault stays within a few dozen pages.
