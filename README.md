# legacy-bitwarden

A printed list of your accounts and passwords, so your family can take care of your estate if you die. It is meant for a legacy envelope, with the will. The command is `legacy-print`. `bw-legacy-print` is the same command.

Source: https://github.com/brad-webb/legacy-bitwarden

## Why this exists

This is for the people you leave behind. When you die, someone you love has to keep the household going and sort the estate. The point is to take the worry out of the "what the hell do I do now?" moment: they get a clear, printed list of your accounts and passwords they can actually use, without needing to be good with computers.

Scott Pape, the Barefoot Investor, calls that packet of papers a Fearless Folder, and he explains it [in his own words](https://www.barefootinvestor.com/articles/im01ik1s2cg3e29mhwukabi3w7p5v4). It is a simple folder, on paper or on a computer, that holds what your family needs if you die unexpectedly: the will, powers of attorney, superannuation binding nominations, a list of bank accounts and investments, funeral wishes, a short letter, and the logins for email, bills, banking and social media. The checklist is in [*The Barefoot Investor for Families*](https://www.barefootinvestor.com/resources). This printout is the login list. It is designed to go in that folder, alongside the will and the other documents.

The printout is meant for someone who may not know much about computers: a cover page, a plain-English guide, an index of names, and then the accounts themselves. Empty fields are left out. Passwords are set in a typewriter font so that `0` and `O`, and `1`, `l` and `I`, look different. A vault of about 500 logins comes out to a few dozen A4 pages, not a binder.

It reads an unencrypted export from Bitwarden, 1Password, LastPass, Dashlane, Keeper, NordPass, Proton Pass, KeePass or KeePassXC, RoboForm, Enpass, Apple Passwords (and older Safari exports), Firefox, and the password store in Chrome and the other Chromium browsers (Edge, Brave, Opera, Vivaldi). The cover names the program the file came from.

## What you get

A cover, a plain-English guide, and then the accounts. These pages are from the fictional Bitwarden sample, printed with the sample banner. Every secret on them is made up. Click a page to open it full size. The whole printout is the [sample PDF](docs/sample-legacy.pdf) (8 A4 pages).

<table>
<tr>
<td width="50%" valign="top">
<a href="docs/images/cover.png"><img src="docs/images/cover.png" alt="Cover page of the sample legacy document, with a banner that every secret is fictional" width="380"></a><br>
<strong>Cover.</strong> Who it is for, the date, which program the list came from, how many items, and blank boxes for the password that opens that program and any other notes.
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
<tr>
<td colspan="2" valign="top">
<a href="docs/images/onepassword-entries.png"><img src="docs/images/onepassword-entries.png" alt="Entries printed from a fictional 1Password export, including an Other details section" width="380"></a><br>
<strong>The same paper from another program.</strong> This page is from the fictional 1Password sample. The cover of that printout says the accounts were copied from 1Password. A PIN and a branch code that are not a username or a password are printed under Other details, so they are not left out.
</td>
</tr>
</table>

## This program stays on your computer

**Nothing is sent anywhere.** `legacy-print` does not open a network connection, does not phone home, and has no telemetry. It only reads the export file you name and writes the PDF (and, if you ask, an HTML file) you name.

Installing it once, with `pip`, does download two small Python libraries (`reportlab` and `segno`). After that you can unplug the network. The program itself never contacts Bitwarden, 1Password, or any other server, and it does not decrypt files.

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
legacy-print --help
```

`bw-legacy-print --help` does the same thing.

To run the tests as well:

```bash
pip install -e ".[dev]"
pytest
```

The PDF uses the DejaVu fonts, which are included in the package, so the look of `0`, `O`, `1`, `l` and `I` does not depend on what else is installed. Their licence is in `src/bw_legacy/fonts/LICENSE.txt`.

## The file has to be unencrypted

A legacy envelope is opened when you are not there to type a password. A file that only opens with a master password, or only with the account that created it, is the wrong file. This program refuses those files and tells you how to export again. It does not try to decrypt them.

That includes:

- Bitwarden `.json (Encrypted)`, whether it is password-protected or account-restricted
- a 1Password OPVault, or a `.1pux` whose data is not plain JSON
- a KeePass or KeePassXC database (`.kdbx` or `.kdb`), including one exported from Keeper
- a Dashlane secure archive (`.dash`)
- a Proton Pass ZIP that contains a PGP message
- an Enpass vault file, or a backup that is not plain JSON

Export the unencrypted file described below, print from that, then delete it.

## Export an unencrypted file

The steps below follow each vendor's current help pages. Menus move. Where a click-path is from an older page, or I could not confirm it on a current page, that is said in the section.

You can pass several files. A password manager and a browser export can go in one document:

```bash
legacy-print 1password-export.1pux chrome-passwords.csv -o legacy.pdf
```

If the same login is in both (same name, username, password, and website), it is printed once.

### Bitwarden

The file must be an **unencrypted** export.

Web vault or the desktop app:

1. Open Bitwarden and unlock it.
2. Go to **Settings → Export vault** (in the desktop app it is under **Tools → Export vault**).
3. File format: **`.json`**.
4. Do not choose `.json (Encrypted)`, “Password protected”, or “Account restricted”.
5. Confirm with your master password and download the file. It is usually named `bitwarden_export_YYYYMMDDHHMMSS.json`.

Command line:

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

```bash
legacy-print bitwarden-export.json -o legacy.pdf
```

### 1Password

1Password's own page is [Export your data](https://support.1password.com/export/). The `.1pux` file is their “1Password Unencrypted Export”. It is a ZIP of JSON. It is not encrypted, despite the name looking technical. CSV only includes Login and Password items, and only some of their fields. Use `.1pux` if you have cards, notes, identities, or anything else.

1Password 8 on a Mac:

1. Open and unlock the 1Password app.
2. **File → Export**, and choose the account.
3. Enter your account password (or sign in with your identity provider, if that is how you unlock).
4. Choose **1PUX**, then **Export Data**.
5. Choose where to save the file. The name is the account's id and ends in `.1pux`.

Windows and Linux: select the **ellipsis (…)** at the top of the sidebar, then **Export**, and choose **1PUX**. The rest matches the Mac steps.

1Password 7 (their support page says it will be retired in early 2027): select the items, right-click, **Export**, and choose a CSV. Do not use a password-protected copy.

The website is not where a full export comes from. Use the desktop app. Do not hand this program an OPVault.

```bash
legacy-print export.1pux -o legacy.pdf
```

### LastPass

LastPass's article [Export vault data as a generic CSV](https://community.lastpass.com/kb/articles/40-export-vault-data-from-lastpass-as-a-generic-csv-file) says the export can only be done from the **browser extension**, not from the phone app. Attachments are not included, and neither are one-time codes stored in LastPass. A Teams or Business admin can turn export off.

1. Select the LastPass icon in the browser toolbar and log in.
2. **Account** tab → **Fix a problem yourself** → **Export vault items** → **Export data for use anywhere**.
3. Enter your master password and choose **Continue**. A CSV downloads.

In LastPass for Safari the file opens in a tab. Right-click that tab and choose **Save Page As…** so you get a real `.csv` file. Their note: if you edit the file, keep the column headers in lowercase.

```bash
legacy-print lastpass.csv -o legacy.pdf
```

### Dashlane

Dashlane's article [Export your Dashlane data to a CSV](https://support.dashlane.com/hc/en-us/articles/32905278138002-Export-your-Dashlane-data-to-a-CSV) (updated November 2026) says you can export on the web, in the browser extension, and on mobile. You get a **ZIP of CSV files**: logins (`credentials`), IDs, payment information, personal information, and Secure Notes. Passkeys are not usable from the CSV, and attachments on notes are not included. A work plan can block export of business items.

On the web:

1. Open the **Vault** menu at the top left and select **Settings**.
2. Select **Export data**.
3. Select **Export to CSV**.
4. Unlock with your master password, biometrics, or PIN if asked.

The ZIP lands in Downloads. Give this program the ZIP, or any one of the CSV files inside it. Do not use a `.dash` secure archive. That file is encrypted.

An older description of the same screen said **My account → Settings → Export Data**. If your Dashlane still looks like that, it is the same export.

```bash
legacy-print dashlane-export.zip -o legacy.pdf
```

### Keeper

Keeper's [Vault Export](https://docs.keeper.io/user-guides/export-and-reports/vault-export) page says the Web Vault and the Desktop app can export. On a company account an administrator may have turned it off.

1. Open the account menu (your email, top right) and choose **Settings → Export**.
2. Choose **CSV** or **JSON**. JSON keeps more of the structure. PDF is a printout of Keeper's own, and encrypted KeePass (`.kdbx`) is a locked database. Do not choose those for this program.
3. Choose **Export**. Enter your master password if asked.

```bash
legacy-print keeper.json -o legacy.pdf
```

### NordPass

NordPass's article [How to export passwords from NordPass](https://support.nordpass.com/hc/en-us/articles/360007646477-How-to-export-passwords-from-NordPass) says export works in the **desktop app** (Windows, Mac, Linux) or the **web vault**. A business admin can turn item exporting off.

1. Log in.
2. Open **Settings** with the cog at the upper left.
3. Under **Import and Export**, select **Export** (some versions of the same screen say **Export items**).
4. Enter your master password and choose **Continue**.
5. Save the `.csv` file. The name looks like `NordPass` and the date.

NordPass does not put one-time codes in this CSV.

```bash
legacy-print NordPass_export.csv -o legacy.pdf
```

### Proton Pass

Proton's article [How to export from Proton Pass](https://proton.me/support/pass-export) says you can export from the **browser extension**, the **web app**, and the **Windows app**. The phone apps cannot export.

The gear icon is in the **☰** menu in the extension and the Windows app, and at the **bottom left** of the web app. Open it, then **Export**. There are three choices:

1. A ZIP containing a **PGP-encrypted** JSON file. This program will not decrypt it.
2. An **unencrypted ZIP** (a JSON file inside). Use this one if you want cards, identities, and custom fields.
3. A **CSV**. Proton says CSV leaves out custom fields and passkeys. Use it only if you just need the logins.

```bash
legacy-print proton-pass.zip -o legacy.pdf
```

### KeePass and KeePassXC

Do not give this program the database itself (`.kdbx` or `.kdb`). That file is encrypted, and it stays encrypted.

KeePass 2: **File → Export → KeePass XML (2.x)**. CSV is also offered. XML keeps custom fields and older passwords; CSV keeps less. This is the export command KeePass has documented for years. The labels in a very new build should still be under File → Export; if they are not, export “KeePass XML (2.x)” from whatever export screen you are shown, and do not save the `.kdbx`.

KeePassXC's user guide describes **Database → Export** to CSV, XML, or HTML, and warns that the file is unencrypted. Choose **XML** if it is offered (it keeps more than CSV). HTML is for printing in a browser; you do not need it if you are using this program.

```bash
legacy-print passwords.xml -o legacy.pdf
```

### RoboForm

RoboForm's help article on exporting logins to CSV (the same article is published in several languages on help.roboform.com) says:

Browser extension:

1. Open the RoboForm icon, then the **⋯** menu, then **Settings**.
2. **Account & Data** → **Export**.
3. Enter your master password and continue.
4. Name the file and export. It is saved as a CSV in Downloads.

Windows desktop app: RoboForm icon in the taskbar → **Options** → **Account & Data** → **Export**. Choose **CSV file**, then the data (Logins, and Notes if you keep any).

Mac: RoboForm menu-bar icon → the **⋯** menu → **Settings** → **Account & Data** → **Export…**, and choose **CSV file**.

RoboForm's login CSV does not include identities, or the cards stored inside them. Export Logins, and Notes if you have them. Do not choose an HTML printout when CSV is offered.

```bash
legacy-print roboform.csv -o legacy.pdf
```

### Enpass

Enpass's help page [Importing from Enpass](https://help.enpass.io/personal/latest/all/importing-from-enpass) tells you how the export is made, because that is how you get a file Enpass can import again:

1. In the desktop app, **File → Export**.
2. Select the vault, and choose **.json**.
3. Choose whether to include items from the Trash or Archive.
4. Choose a folder and click **Export**.

That JSON is unencrypted. Enpass says to delete it after you have used it. A vault file (`.enpassdb`) or a password-protected backup is the wrong file. The current help page does not show a password box on this export. If your version asks for one, leave it unset. This program cannot open a protected file.

```bash
legacy-print enpass.json -o legacy.pdf
```

### Apple Passwords and Safari

Apple's guide [Export passwords from your Mac](https://support.apple.com/guide/passwords/export-passwords-mchl35b12625/mac) is for the **Passwords** app on a current Mac:

1. Open the Passwords app.
2. **File → Export All Passwords to File…** (one account is **File → Export Selected Password to File**).
3. Click **Export Passwords**, choose where to save, and click **Save**.

The file is a CSV, usually `Passwords.csv`, and it is not encrypted. Apple says you cannot export Wi-Fi passwords, passwords in a shared group you did not create, or Sign in with Apple. The iPhone and iPad can send passwords to another app, but not this CSV. Use a Mac.

Safari does not keep a separate list. On a current Mac those passwords are the Passwords app. On a Mac older than that app, the export lived in Safari's password settings. I am not quoting a current Apple page for that older menu. If you still have it, the file is the same kind of CSV (older files sometimes only have Title, URL, Username, and Password). The cover says **Apple Passwords** unless you pass `--format safari`.

```bash
legacy-print Passwords.csv -o legacy.pdf
legacy-print Passwords.csv --format safari -o legacy.pdf
```

### Google Password Manager, Chrome, Edge, Brave, Opera, and Vivaldi

These browsers save passwords in the same kind of CSV (`name,url,username,password`, and sometimes `note`). The file does not say which browser wrote it, so the cover says **Google Password Manager** unless you pass `--format`.

Chrome, from [Google's help](https://support.google.com/chrome/answer/13068232):

1. Open Chrome on a computer.
2. **⋮ → Passwords and autofill → Google Password Manager → Settings** (the gear).
3. Under **Export passwords**, select **Download file**.
4. The computer asks for your login password, then you save the CSV.

Edge, from [Microsoft's help](https://support.microsoft.com/en-us/edge/export-passwords-in-microsoft-edge): **… → Passwords**, then **Export passwords**, then **Export**. Edge on Android or iOS cannot export.

Brave's help (the Password Manager article) says: **Settings → Autofill → Password Manager → Settings** (top left of that page) → **Export passwords → Download file**. `brave://settings/passwords` opens the same place. That article is older than Chrome's current wording, so the labels may have moved toward “Google Password Manager” or “Password Manager”.

Opera's current help ([Web preferences](https://help.opera.com/en/latest/web-preferences/)): **Settings → Advanced → Privacy and security → Passwords**, then **Settings** in that panel, then **Export passwords → Download file**. `opera://password-manager/settings` opens the export button directly.

Vivaldi's help ([Password management](https://help.vivaldi.com/desktop/privacy/password-management/)): **Settings → Privacy and Security → Passwords → Export passwords**, or **File → Export → Export Passwords**. `vivaldi:password-manager/settings` is the same screen. The computer asks for your login password.

```bash
legacy-print chrome-passwords.csv -o legacy.pdf
legacy-print edge-passwords.csv --format edge -o legacy.pdf
```

`--format` can be `chrome`, `edge`, `brave`, `opera`, `vivaldi`, or `google`.

### Firefox

Firefox's article [Export login data from Firefox](https://support.mozilla.org/en-US/kb/export-login-data-firefox):

1. Open the menu and choose **Passwords**. That opens `about:logins`.
2. Open the menu at the top right of that page.
3. Choose **Export Logins…** (some versions say **Export Passwords…**).
4. Confirm the warning. If Firefox asks for a Primary Password, that unlocks the browser. It is not a password on the file.
5. Save the CSV.

The phone apps are not where this export lives. Use Firefox on a computer. The CSV has no folders and no one-time codes.

```bash
legacy-print firefox-logins.csv -o legacy.pdf
```

## Print it

```bash
legacy-print bitwarden-export.json -o legacy.pdf
```

That writes an A4 PDF. Add your name on the cover if you want it printed rather than handwritten:

```bash
legacy-print bitwarden-export.json -o legacy.pdf --owner "Brad"
```

Other useful runs:

```bash
# Also write an HTML copy you can open in a browser, still with no network
legacy-print export.1pux -o legacy.pdf --html legacy.html

# A browser export and a password manager, in one document
legacy-print chrome-passwords.csv export.1pux -o legacy.pdf

# The file looks like every other Chromium CSV. Name the browser on the cover.
legacy-print passwords.csv --format edge -o legacy.pdf

# US Letter instead of A4
legacy-print export.json -o legacy.pdf --paper letter

# Leave work accounts out, and anything whose name starts with "temp-"
legacy-print export.json -o legacy.pdf \
  --exclude-folder "Work" \
  --exclude-name "temp-*"

# Include old passwords (off unless you ask)
legacy-print export.json -o legacy.pdf --password-history
```

If you leave `-o` out, one export becomes `<export>-legacy.pdf` in the current folder. Several exports become `legacy.pdf`.

### What you can switch

| Option | Default | What it does |
| --- | --- | --- |
| `--format NAME` | `auto` | Which program the file came from, if it cannot be recognised. `auto` reads the file. `chrome`, `edge`, `brave`, `opera`, `vivaldi`, and `safari` only change the name on the cover when the file is the usual CSV for that browser. |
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

Folders, groups, vaults, and collections are treated the same way: they become the groups on the paper. Tags are printed on the entry. Items in the rubbish bin are skipped. Web addresses are printed without the part after `?`, because that sometimes contains a one-time code.

A field this program does not have a standard line for is printed under **Other details**, with its original name. Named extras such as a PIN stay labelled.

A login that also has a passkey gets a short note that a passkey cannot be typed. The private key material is not printed. Use the username and password, or have someone technical import the original export.

## What the paper contains

1. **Cover.** Who it is for, the date, which program the list came from, how many items, a box for the password that opens that program (it is not stored with the other passwords, so it cannot be printed), and a box for anything else you want to write. For Bitwarden that box is the master password. For 1Password it is the account password and the Secret Key. For a browser it is the computer login, or the account the browser syncs to.
2. **How to use this document.** What a password manager is, what a username, password, and website are, that letters are case-sensitive, and how a one-time key works with an authenticator app on a phone. The guide names the program the list came from.
3. **Index of names**, with page numbers.
4. **The accounts**, alphabetical inside each folder. The website’s domain is in bold. Passwords, PINs, card numbers, and one-time keys are in DejaVu Sans Mono. Random-looking passwords are split into small groups so they are easier to read; the gaps are not part of the password. A password that contains a space shows a visible space mark. When a password has a few look-alike characters, a “Check:” line says which is which.

The fictional Bitwarden sample is 8 A4 pages. The smaller samples under `samples/formats/` are 4 or 5 pages.

## After you print

- Print at home if you can. A printer at work, in a library, or on a network can keep a copy of the job. Do not use a shared printer that stores jobs.
- The password that opens the password manager is usually **not** in the export. Bitwarden's master password, 1Password's account password and Secret Key, KeePass's database password, and a browser's computer login are all like that. Write the one your family needs on the cover, in pen, if they should be able to open the program itself. They can use the printed passwords without it.
- Keep the paper with your will, or in a locked drawer. Do not photograph the pages, email them, or put them in a cloud drive.
- When an important password changes, print a new copy and destroy the old one. A cross-cut shredder is better than a bin.
- Delete the unencrypted export and the PDF once the paper is in its envelope:

```bash
shred -u bitwarden-export.json legacy.pdf
```

`shred` overwrites the file and then removes it. On an SSD, or on some filesystems, that cannot promise every old copy is gone. Still delete the file, do not leave it in Downloads, and do not copy it to a backup disk or a cloud drive. The paper in the envelope is the copy you meant to keep.

## Sample

`samples/sample-bitwarden-export.json` is a fictional vault: logins, a long note, custom fields, a one-time key, a card, an identity, an SSH key, folders, and an item in the rubbish bin. Every secret in it is made up. The SSH key was generated for the sample and is not authorised anywhere. `samples/sample-legacy.pdf` and `docs/sample-legacy.pdf` are what the tool prints from it, with a banner that says so.

```bash
legacy-print samples/sample-bitwarden-export.json \
  -o samples/sample-legacy.pdf \
  --owner "Alex Example" \
  --sample-banner \
  --date 2026-12-11
```

`samples/formats/` has a fictional export for every other supported program, plus a few encrypted files that the tool refuses. Regenerate them with `python samples/make_format_samples.py`. Regenerate the Bitwarden JSON with `python samples/make_sample_export.py`.

```bash
legacy-print samples/formats/1password.1pux \
  -o /tmp/onepassword-legacy.pdf \
  --owner "Alex Example" \
  --sample-banner \
  --date 2026-12-11
```

## Tests

```bash
pytest
```

The tests check Bitwarden parsing (including a refusal of password-protected and account-restricted exports), that empty fields are omitted, that password history stays out unless asked, and that a 500-login vault stays within a few dozen pages. They also parse each sample export, check that the format is recognised, and check that encrypted files are refused.
