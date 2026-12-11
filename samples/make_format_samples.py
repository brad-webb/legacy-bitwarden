"""Write fictional exports for every supported password manager.

Every secret in these files is made up. Nothing here is a real account.
Run from the repository root: python samples/make_format_samples.py
"""

from __future__ import annotations

import csv
import json
import zipfile
from io import BytesIO, StringIO
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent / "formats"
ENC = ROOT / "encrypted"

BANK_URL = "https://everyday-bank.example/login"
BANK_USER = "alex@example.com"
BANK_PASS = "c0astal-Lamp-1"
TOTP_URI = (
    "otpauth://totp/Everyday%20bank:alex@example.com"
    "?secret=JBSWY3DPEHPK3PXP&issuer=Everyday%20bank&algorithm=SHA1&digits=6&period=30"
)
APPLE_TOTP = "otpauth://totp?secret=JBSWY3DPEHPK3PXP&algorithm=SHA1&digits=6&period=30"
EMAIL_URL = "https://mail.example"
EMAIL_PASS = "blue-parrot-19"
CARD = "4111111111111111"
DELETED_PASS = "DELETED-ITEM-PASSWORD-SHOULD-NOT-APPEAR"

PRIVATE_KEY = """-----BEGIN OPENSSH PRIVATE KEY-----
b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW
QyNTUxOQAAACBm/m5KaqeOWaghstuL1kscFOPiKn/cds/CU6H/tLY/qwAAAKDILVEoyC1R
KAAAAAtzc2gtZWQyNTUxOQAAACBm/m5KaqeOWaghstuL1kscFOPiKn/cds/CU6H/tLY/qw
AAAEDzMMG8fy+SjrkD8KPostk75kaUvKD4S9DLSz7oqoMgUWb+bkpqp45ZqCGy24vWSxwU
4+Iqf9x2z8JTof+0tj+rAAAAGmZha2Utc2FtcGxlLW5vdC1hLXJlYWwta2V5AQID
-----END OPENSSH PRIVATE KEY-----
"""
PUBLIC_KEY = (
    "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGb+bkpqp45ZqCGy24vWSxwU4+Iqf9x2z8JTof+0tj+r "
    "fake-sample-not-a-real-key"
)
FINGERPRINT = "SHA256:ZzT0svn7Vt6otpv+M5sDZSAfXZ/6jVxp1siUAZDarhw"


def csv_text(headers: list[str], rows: list[list[str]]) -> str:
    buffer = StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue()


def write(name: str, text: str) -> None:
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_bytes(name: str, payload: bytes) -> None:
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def zip_bytes(members: dict[str, str | bytes]) -> bytes:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, payload in members.items():
            data = payload if isinstance(payload, bytes) else payload.encode("utf-8")
            archive.writestr(name, data)
    return buffer.getvalue()


def bitwarden_csv() -> None:
    write(
        "bitwarden.csv",
        csv_text(
            ["folder", "favorite", "type", "name", "notes", "fields", "reprompt", "login_uri", "login_username", "login_password", "login_totp"],
            [[
                "Banking",
                "0",
                "login",
                "Everyday bank",
                "The card lives in the blue wallet.",
                "PIN: 9031\nBranch code: 000-000",
                "0",
                BANK_URL,
                BANK_USER,
                BANK_PASS,
                "JBSWY3DPEHPK3PXP",
            ]],
        ),
    )


def onepassword() -> None:
    bank = {
        "uuid": "item-bank",
        "state": "active",
        "categoryUuid": "001",
        "overview": {
            "title": "Everyday bank",
            "url": BANK_URL,
            "urls": [{"label": "website", "url": BANK_URL}],
            "tags": ["joint"],
        },
        "details": {
            "loginFields": [
                {"value": BANK_USER, "name": "username", "designation": "username", "fieldType": "T"},
                {"value": BANK_PASS, "name": "password", "designation": "password", "fieldType": "P"},
            ],
            "notesPlain": "The card lives in the blue wallet.",
            "sections": [
                {
                    "title": "Extra",
                    "fields": [
                        {"title": "one-time password", "id": "TOTP_1", "value": {"totp": TOTP_URI}},
                        {"title": "PIN", "id": "pin", "value": {"concealed": "9031"}},
                        {"title": "Branch code", "id": "branch", "value": {"string": "000-000"}},
                    ],
                }
            ],
            "passwordHistory": [{"value": "old-coastal-lamp", "time": 1700000000}],
        },
    }
    card = {
        "uuid": "item-card",
        "state": "active",
        "categoryUuid": "002",
        "overview": {"title": "Everyday debit", "tags": []},
        "details": {
            "sections": [
                {
                    "title": "Card",
                    "fields": [
                        {"title": "cardholder", "id": "cardholder", "value": {"string": "Alex Example"}},
                        {"title": "number", "id": "ccnum", "value": {"creditCardNumber": CARD}},
                        {"title": "expiry", "id": "expiry", "value": {"monthYear": 202812}},
                        {"title": "verification number", "id": "cvv", "value": {"concealed": "123"}},
                        {"title": "type", "id": "type", "value": {"creditCardType": "Visa"}},
                    ],
                }
            ]
        },
    }
    note = {
        "uuid": "item-note",
        "state": "active",
        "categoryUuid": "003",
        "overview": {"title": "Where important papers are"},
        "details": {"notesPlain": "The will is in the blue folder, second drawer of the study."},
        "file": {"path": "files/will-location.txt"},
    }
    identity = {
        "uuid": "item-id",
        "state": "active",
        "categoryUuid": "004",
        "overview": {"title": "Alex Example"},
        "details": {
            "sections": [
                {
                    "title": "Identity",
                    "fields": [
                        {"title": "first name", "id": "firstname", "value": {"string": "Alex"}},
                        {"title": "last name", "id": "lastname", "value": {"string": "Example"}},
                        {"title": "address", "id": "address", "value": {"string": "12 Sample Street"}},
                        {"title": "city", "id": "city", "value": {"string": "Parramatta"}},
                        {"title": "state", "id": "state", "value": {"string": "NSW"}},
                        {"title": "postal", "id": "zip", "value": {"string": "2150"}},
                        {"title": "country", "id": "country", "value": {"string": "Australia"}},
                        {"title": "email", "id": "email", "value": {"email": {"email_address": BANK_USER}}},
                        {"title": "licence number", "id": "license", "value": {"concealed": "EX-0000"}},
                    ],
                }
            ]
        },
    }
    ssh = {
        "uuid": "item-ssh",
        "state": "active",
        "categoryUuid": "114",
        "overview": {"title": "Home server"},
        "details": {
            "sections": [
                {
                    "title": "Key",
                    "fields": [
                        {
                            "title": "key pair",
                            "id": "sshkey",
                            "value": {
                                "sshKey": {
                                    "privateKey": PRIVATE_KEY.strip(),
                                    "publicKey": PUBLIC_KEY,
                                    "fingerprint": FINGERPRINT,
                                }
                            },
                        }
                    ],
                }
            ]
        },
    }
    gone = {
        "uuid": "item-gone",
        "state": "deleted",
        "categoryUuid": "001",
        "overview": {"title": "Closed streaming account", "url": "https://stream.example"},
        "details": {
            "loginFields": [
                {"value": "alex", "designation": "username"},
                {"value": DELETED_PASS, "designation": "password"},
            ]
        },
    }
    email = {
        "uuid": "item-mail",
        "state": "active",
        "categoryUuid": "111",
        "overview": {"title": "Personal email", "url": EMAIL_URL},
        "details": {
            "loginFields": [
                {"value": BANK_USER, "designation": "username"},
                {"value": EMAIL_PASS, "designation": "password"},
            ]
        },
    }
    payload = {
        "accounts": [
            {
                "attrs": {
                    "accountName": "Example",
                    "name": "Example",
                    "email": BANK_USER,
                    "uuid": "acct-sample-not-real",
                },
                "vaults": [
                    {
                        "attrs": {"uuid": "vault-house", "name": "Household", "type": "P"},
                        "items": [bank, card, note, gone],
                    },
                    {
                        "attrs": {"uuid": "vault-personal", "name": "Personal", "type": "P"},
                        "items": [email, identity, ssh],
                    },
                ],
            }
        ]
    }
    attributes = {
        "version": 3,
        "description": "1Password Unencrypted Export",
        "createdAt": 1765400000,
    }
    write_bytes(
        "1password.1pux",
        zip_bytes(
            {
                "export.attributes": json.dumps(attributes),
                "export.data": json.dumps(payload),
                "files/will-location.txt": "fictional attachment, not a real document\n",
            }
        ),
    )
    write(
        "1password.csv",
        csv_text(
            ["Title", "Url", "Username", "Password", "OTPAuth", "Favorite", "Archived", "Tags", "Notes"],
            [[
                "Everyday bank",
                BANK_URL,
                BANK_USER,
                BANK_PASS,
                TOTP_URI,
                "false",
                "false",
                "joint",
                "The card lives in the blue wallet.",
            ], [
                "Personal email",
                EMAIL_URL,
                BANK_USER,
                EMAIL_PASS,
                "",
                "true",
                "false",
                "",
                "",
            ]],
        ),
    )
    write_bytes(
        "encrypted/1password-protected.1pux",
        zip_bytes(
            {
                "export.attributes": json.dumps({"version": 2, "encrypted": True, "description": "password protected"}),
                "export.data": "this-is-not-json-and-not-a-real-secret",
            }
        ),
    )


def lastpass() -> None:
    card_extra = "\n".join(
        [
            "NoteType:Credit Card",
            "Name on Card:Alex Example",
            "Type:Visa",
            "Number:4111111111111111",
            "Security Code:123",
            "Expiration Date:12/2028",
            "Rewards number:SAMPLE-0000",
        ]
    )
    write(
        "lastpass.csv",
        csv_text(
            ["url", "username", "password", "totp", "extra", "name", "grouping", "fav"],
            [
                [BANK_URL, BANK_USER, BANK_PASS, "", "The card lives in the blue wallet.", "Everyday bank", "Banking", "0"],
                [EMAIL_URL, BANK_USER, EMAIL_PASS, "", "", "Personal email", "Email", "0"],
                ["http://sn", "", "", "", card_extra, "Everyday debit", "Money", "0"],
                ["http://sn", "", "", "", "The will is in the blue folder.", "Where important papers are", "Home", "0"],
            ],
        ),
    )


def dashlane() -> None:
    credentials = csv_text(
        ["username", "username2", "username3", "title", "password", "note", "url", "category", "otpSecret"],
        [[
            BANK_USER,
            "joint@example.com",
            "",
            "Everyday bank",
            BANK_PASS,
            "The card lives in the blue wallet.",
            BANK_URL,
            "Banking",
            TOTP_URI,
        ], [
            BANK_USER,
            "",
            "",
            "Personal email",
            EMAIL_PASS,
            "",
            EMAIL_URL,
            "Email",
            "",
        ]],
    )
    notes = csv_text(
        ["title", "note", "category"],
        [["Where important papers are", "The will is in the blue folder.", "Home"]],
    )
    payments = csv_text(
        ["type", "account_name", "account_holder", "cc_number", "code", "expiration_month", "expiration_year", "name", "account_number", "routing_number"],
        [["payment_card", "Alex Example", "", CARD, "123", "12", "2028", "Everyday debit", "", ""],
         ["bank", "Household account", "Alex Example", "", "", "", "", "", "001234567", "000000"]],
    )
    ids = csv_text(
        ["type", "number", "name", "issue_date", "expiration_date", "place_of_issue", "state"],
        [["passport", "P0000000", "Alex Example", "2020-1-2", "2030-1-2", "Australia", ""]],
    )
    personal = csv_text(
        ["type", "title", "first_name", "middle_name", "last_name", "login", "email", "phone_number", "address", "country", "state", "city", "zip", "item_name"],
        [
            ["name", "Mr", "Alex", "", "Example", BANK_USER, "", "", "", "", "", "", "", ""],
            ["email", "", "", "", "", "", BANK_USER, "", "", "", "", "", "", "Home email"],
            ["address", "", "", "", "", "", "", "", "12 Sample Street", "Australia", "NSW", "Parramatta", "2150", "Home"],
        ],
    )
    write("dashlane-credentials.csv", credentials)
    write_bytes(
        "dashlane.zip",
        zip_bytes(
            {
                "credentials.csv": credentials,
                "securenotes.csv": notes,
                "payments.csv": payments,
                "ids.csv": ids,
                "personalInfo.csv": personal,
            }
        ),
    )
    write("encrypted/dashlane.dash", "DASH\nthis is a fake encrypted archive, not a real vault\n")


def keeper() -> None:
    write(
        "keeper.json",
        json.dumps(
            {
                "records": [
                    {
                        "title": "Everyday bank",
                        "$type": "login",
                        "login": BANK_USER,
                        "password": BANK_PASS,
                        "login_url": BANK_URL,
                        "notes": "The card lives in the blue wallet.",
                        "folders": [{"folder": "Banking"}],
                        "custom_fields": {"PIN": "9031", "$oneTimeCode": TOTP_URI, "Branch code": "000-000"},
                    },
                    {
                        "title": "Everyday debit",
                        "$type": "bankCard",
                        "cardholderName": "Alex Example",
                        "cardNumber": CARD,
                        "cardExpirationDate": "12/2028",
                        "cardSecurityCode": "123",
                        "folders": [{"folder": "Money"}],
                    },
                    {
                        "title": "Alex Example",
                        "$type": "address",
                        "firstName": "Alex",
                        "lastName": "Example",
                        "address1": "12 Sample Street",
                        "city": "Parramatta",
                        "state": "NSW",
                        "zip": "2150",
                        "country": "Australia",
                        "email": BANK_USER,
                    },
                    {
                        "title": "Where important papers are",
                        "$type": "encryptedNotes",
                        "notes": "The will is in the blue folder.",
                        "folders": [{"shared_folder": "Family", "folder": "Home"}],
                    },
                ]
            },
            indent=2,
        ) + "\n",
    )
    write(
        "keeper.csv",
        csv_text(
            ["Folder", "Title", "Login", "Password", "Website Address", "Notes", "Shared Folder", "Custom Fields"],
            [[
                "Banking",
                "Everyday bank",
                BANK_USER,
                BANK_PASS,
                BANK_URL,
                "The card lives in the blue wallet.",
                "",
                "PIN: 9031\nBranch code: 000-000",
            ]],
        ),
    )


def nordpass() -> None:
    write(
        "nordpass.csv",
        csv_text(
            [
                "name", "url", "additional_urls", "username", "password", "note",
                "cardholdername", "cardnumber", "cvc", "pin", "expirydate", "zipcode",
                "folder", "full_name", "phone_number", "email", "address1", "address2",
                "city", "country", "state", "type", "custom_fields",
            ],
            [
                ["Everyday bank", BANK_URL, "https://www.everyday-bank.example", BANK_USER, BANK_PASS,
                 "The card lives in the blue wallet.", "", "", "", "", "", "", "Banking", "", "", "", "", "", "", "", "", "password",
                 '[{"name": "Branch code", "value": "000-000", "type": "text"}]'],
                ["Everyday debit", "", "", "", "", "", "Alex Example", CARD, "123", "9031", "12/2028", "2150",
                 "Money", "", "", "", "", "", "", "", "", "credit_card", ""],
                ["Alex Example", "", "", "", "", "", "", "", "", "", "", "", "Personal", "Alex Example",
                 "0400 000 000", BANK_USER, "12 Sample Street", "", "Parramatta", "Australia", "NSW", "identity", ""],
                ["Where important papers are", "", "", "", "", "The will is in the blue folder.",
                 "", "", "", "", "", "", "Home", "", "", "", "", "", "", "", "", "secure_note", ""],
            ],
        ),
    )


def proton() -> None:
    payload = {
        "userId": "user-sample-not-real",
        "vaults": {
            "share-sample": {
                "name": "Personal",
                "items": [
                    {
                        "itemId": "item-bank",
                        "state": 1,
                        "data": {
                            "type": "login",
                            "metadata": {"name": "Everyday bank", "note": "The card lives in the blue wallet."},
                            "content": {
                                "username": BANK_USER,
                                "password": BANK_PASS,
                                "urls": [BANK_URL],
                                "totpUri": TOTP_URI,
                                "passkeys": [{"rpId": "everyday-bank.example", "userName": BANK_USER, "privateKey": "DO-NOT-PRINT"}],
                            },
                            "extraFields": [
                                {"fieldName": "PIN", "type": "hidden", "data": {"content": "9031"}},
                                {"fieldName": "Branch code", "type": "text", "data": {"content": "000-000"}},
                            ],
                        },
                    },
                    {
                        "itemId": "item-card",
                        "state": 1,
                        "data": {
                            "type": "creditCard",
                            "metadata": {"name": "Everyday debit", "note": ""},
                            "content": {
                                "cardholderName": "Alex Example",
                                "cardType": "Visa",
                                "number": CARD,
                                "verificationNumber": "123",
                                "expirationDate": "12/2028",
                                "pin": "9031",
                            },
                            "extraFields": [],
                        },
                    },
                    {
                        "itemId": "item-id",
                        "state": 1,
                        "data": {
                            "type": "identity",
                            "metadata": {"name": "Alex Example", "note": ""},
                            "content": {
                                "firstName": "Alex",
                                "lastName": "Example",
                                "email": BANK_USER,
                                "streetAddress": "12 Sample Street",
                                "city": "Parramatta",
                                "stateOrProvince": "NSW",
                                "zipOrPostalCode": "2150",
                                "countryOrRegion": "Australia",
                                "licenseNumber": "EX-0000",
                            },
                            "extraFields": [],
                        },
                    },
                    {
                        "itemId": "item-note",
                        "state": 1,
                        "data": {
                            "type": "note",
                            "metadata": {"name": "Where important papers are", "note": "The will is in the blue folder."},
                            "content": {},
                            "extraFields": [],
                        },
                    },
                    {
                        "itemId": "item-gone",
                        "state": 2,
                        "data": {
                            "type": "login",
                            "metadata": {"name": "Closed streaming account", "note": ""},
                            "content": {"username": "alex", "password": DELETED_PASS, "urls": ["https://stream.example"]},
                            "extraFields": [],
                        },
                    },
                ],
            }
        },
    }
    text = json.dumps(payload, indent=2) + "\n"
    write("proton.json", text)
    write_bytes("proton.zip", zip_bytes({"Proton Pass/data.json": text}))
    write(
        "proton.csv",
        csv_text(
            ["type", "name", "url", "email", "username", "password", "note", "totp", "createTime", "modifyTime", "vault"],
            [[
                "login",
                "Everyday bank",
                BANK_URL,
                "",
                BANK_USER,
                BANK_PASS,
                "The card lives in the blue wallet.",
                TOTP_URI,
                "1700000000",
                "1700000000",
                "Personal",
            ]],
        ),
    )
    write(
        "encrypted/proton.pgp",
        "-----BEGIN PGP MESSAGE-----\n\nfake sample ciphertext, not a real message\n-----END PGP MESSAGE-----\n",
    )
    write_bytes(
        "encrypted/proton-encrypted.zip",
        zip_bytes({"Proton Pass/data.pgp": "-----BEGIN PGP MESSAGE-----\nfake\n-----END PGP MESSAGE-----\n"}),
    )


def keepass() -> None:
    xml = f"""<?xml version="1.0" encoding="utf-8" standalone="yes"?>
<KeePassFile>
  <Meta><DatabaseName>Sample</DatabaseName></Meta>
  <Root>
    <Group>
      <Name>Sample</Name>
      <Group>
        <Name>Banking</Name>
        <Entry>
          <String><Key>Title</Key><Value>Everyday bank</Value></String>
          <String><Key>UserName</Key><Value>{BANK_USER}</Value></String>
          <String><Key>Password</Key><Value ProtectInMemory="True">{BANK_PASS}</Value></String>
          <String><Key>URL</Key><Value>{BANK_URL}</Value></String>
          <String><Key>Notes</Key><Value>The card lives in the blue wallet.</Value></String>
          <String><Key>otp</Key><Value>{escape(TOTP_URI)}</Value></String>
          <String><Key>PIN</Key><Value>9031</Value></String>
          <String><Key>Branch code</Key><Value>000-000</Value></String>
          <Tags>joint</Tags>
          <History>
            <Entry>
              <String><Key>Password</Key><Value>old-coastal-lamp</Value></String>
              <Times><LastModificationTime>2024-03-03T00:00:00Z</LastModificationTime></Times>
            </Entry>
          </History>
        </Entry>
      </Group>
      <Group>
        <Name>Home</Name>
        <Entry>
          <String><Key>Title</Key><Value>Home server</Value></String>
          <String><Key>Notes</Key><Value>A made-up key for the sample.</Value></String>
          <String><Key>Private Key</Key><Value>{escape(PRIVATE_KEY.strip())}</Value></String>
          <String><Key>Public Key</Key><Value>{escape(PUBLIC_KEY)}</Value></String>
          <String><Key>Fingerprint</Key><Value>{FINGERPRINT}</Value></String>
        </Entry>
      </Group>
      <Group>
        <Name>Recycle Bin</Name>
        <Entry>
          <String><Key>Title</Key><Value>Closed streaming account</Value></String>
          <String><Key>Password</Key><Value>{DELETED_PASS}</Value></String>
        </Entry>
      </Group>
    </Group>
  </Root>
</KeePassFile>
"""
    write("keepass.xml", xml)
    write(
        "keepassxc.csv",
        csv_text(
            ["Group", "Title", "Username", "Password", "URL", "Notes", "TOTP", "Icon", "Last Modified", "Created"],
            [["Banking", "Everyday bank", BANK_USER, BANK_PASS, BANK_URL, "The card lives in the blue wallet.", TOTP_URI, "0", "2024-03-03T00:00:00Z", "2020-01-01T00:00:00Z"]],
        ),
    )
    write_bytes("encrypted/keepass.kdbx", b"\x03\xd9\xa2\x9a\x67\xfb\x4b\xb5" + b"\x00" * 32)


def roboform() -> None:
    write(
        "roboform.csv",
        csv_text(
            ["Name", "Url", "MatchUrl", "Login", "Pwd", "Note", "Folder"],
            [[
                "Everyday bank",
                BANK_URL,
                "https://everyday-bank.example",
                BANK_USER,
                BANK_PASS,
                "The card lives in the blue wallet.",
                "Banking",
            ]],
        ),
    )


def enpass() -> None:
    write(
        "enpass.json",
        json.dumps(
            {
                "items": [
                    {
                        "title": "Everyday bank",
                        "note": "The card lives in the blue wallet.",
                        "category": "login",
                        "template_type": "login.default",
                        "folders": ["Banking"],
                        "archived": 0,
                        "fields": [
                            {"label": "Username", "type": "username", "value": BANK_USER},
                            {"label": "Password", "type": "password", "value": BANK_PASS, "sensitive": 1},
                            {"label": "URL", "type": "url", "value": BANK_URL},
                            {"label": "One-time code", "type": "totp", "value": TOTP_URI},
                            {"label": "PIN", "type": "pin", "value": "9031", "sensitive": 1},
                            {"label": "Branch code", "type": "text", "value": "000-000"},
                        ],
                    },
                    {
                        "title": "Everyday debit",
                        "category": "creditcard",
                        "template_type": "creditcard.default",
                        "folders": ["Money"],
                        "fields": [
                            {"label": "Cardholder", "type": "ccName", "value": "Alex Example"},
                            {"label": "Number", "type": "ccNumber", "value": CARD},
                            {"label": "CVV", "type": "ccCvv", "value": "123"},
                            {"label": "Expiry", "type": "ccExpiry", "value": "12/2028"},
                        ],
                    },
                    {
                        "title": "Where important papers are",
                        "note": "The will is in the blue folder.",
                        "category": "note",
                        "folders": ["Home"],
                        "fields": [],
                    },
                    {
                        "title": "Closed streaming account",
                        "category": "login",
                        "trashed": 1,
                        "fields": [
                            {"label": "Username", "type": "username", "value": "alex"},
                            {"label": "Password", "type": "password", "value": DELETED_PASS},
                        ],
                    },
                ]
            },
            indent=2,
        ) + "\n",
    )
    write("encrypted/enpass-backup.bin", "ENPASS-BACKUP-ENCRYPTED\nnot json and not a real vault\n")


def apple() -> None:
    write(
        "apple-passwords.csv",
        csv_text(
            ["Title", "URL", "Username", "Password", "Notes", "OTPAuth"],
            [[
                "Everyday bank",
                BANK_URL,
                BANK_USER,
                BANK_PASS,
                "The card lives in the blue wallet.",
                APPLE_TOTP,
            ], [
                "Personal email",
                EMAIL_URL,
                BANK_USER,
                EMAIL_PASS,
                "",
                "",
            ]],
        ),
    )
    write(
        "safari.csv",
        csv_text(
            ["Title", "URL", "Username", "Password"],
            [["Everyday bank", BANK_URL, BANK_USER, BANK_PASS]],
        ),
    )


def browsers() -> None:
    header = ["name", "url", "username", "password", "note"]
    write(
        "chrome.csv",
        csv_text(
            header,
            [
                ["Everyday bank", BANK_URL, BANK_USER, BANK_PASS, "The card lives in the blue wallet."],
                ["Personal email", EMAIL_URL, BANK_USER, EMAIL_PASS, ""],
            ],
        ),
    )
    write("edge.csv", csv_text(header, [["Edge example", "https://edge.example", "edge@example.com", "edge-sample-pass", ""]]))
    write("brave.csv", csv_text(header, [["Brave example", "https://brave.example", "brave@example.com", "brave-sample-pass", ""]]))
    write("opera.csv", csv_text(header, [["Opera example", "https://opera.example", "opera@example.com", "opera-sample-pass", ""]]))
    write("vivaldi.csv", csv_text(header, [["Vivaldi example", "https://vivaldi.example", "vivaldi@example.com", "vivaldi-sample-pass", ""]]))
    write(
        "firefox.csv",
        csv_text(
            ["url", "username", "password", "httpRealm", "formActionOrigin", "guid", "timeCreated", "timeLastUsed", "timePasswordChanged"],
            [[
                BANK_URL,
                BANK_USER,
                BANK_PASS,
                "Sample realm",
                "https://everyday-bank.example/signin",
                "guid-sample-not-real",
                "1700000000000",
                "1700000000000",
                "1700000000000",
            ]],
        ),
    )


def main() -> None:
    ENC.mkdir(parents=True, exist_ok=True)
    bitwarden_csv()
    onepassword()
    lastpass()
    dashlane()
    keeper()
    nordpass()
    proton()
    keepass()
    roboform()
    enpass()
    apple()
    browsers()
    print(f"Wrote samples in {ROOT}")


if __name__ == "__main__":
    main()
