"""Write the fictional sample Bitwarden export.

Every secret in the file is made up. The SSH key was generated for this
sample and is not authorised anywhere.
"""

from __future__ import annotations

import json
from pathlib import Path

SENTINEL_ID = "11111111-2222-3333-4444-555555555555"
SENTINEL_DATE = "2019-08-07T06:05:04.003Z"
FOLDER_SENTINEL = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"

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

FOLDERS = [
    ("banking", "Banking"),
    ("email", "Email"),
    ("government", "Government"),
    ("home", "Home"),
    ("health", "Health"),
    ("money", "Money"),
    ("shopping", "Shopping"),
    ("work", "Work"),
    ("travel", "Travel"),
    ("personal", "Personal"),
]


def folder_id(key: str) -> str:
    return f"{FOLDER_SENTINEL}-{key}"


def item(name, item_type, folder, **kwargs):
    payload = {
        "passwordHistory": kwargs.pop("passwordHistory", None),
        "revisionDate": SENTINEL_DATE,
        "creationDate": "2020-01-15T00:00:00.000Z",
        "deletedDate": kwargs.pop("deletedDate", None),
        "object": "item",
        "id": kwargs.pop("id", SENTINEL_ID),
        "organizationId": None,
        "folderId": folder_id(folder) if folder else None,
        "type": item_type,
        "reprompt": 0,
        "name": name,
        "notes": kwargs.pop("notes", None),
        "favorite": False,
        "fields": kwargs.pop("fields", []),
        "login": kwargs.pop("login", None),
        "secureNote": kwargs.pop("secureNote", None),
        "card": kwargs.pop("card", None),
        "identity": kwargs.pop("identity", None),
        "sshKey": kwargs.pop("sshKey", None),
        "collectionIds": None,
    }
    payload.update(kwargs)
    return payload


def login(username, password, uri=None, totp=None, uris=None, fido=None):
    if uris is None:
        uris = [{"match": None, "uri": uri}] if uri else []
    return {
        "fido2Credentials": fido or [],
        "uris": uris,
        "username": username,
        "password": password,
        "totp": totp,
        "passwordRevisionDate": None,
    }


def main() -> None:
    folders = [{"id": folder_id(key), "name": name} for key, name in FOLDERS]
    papers = (
        "The will is in the blue folder, second drawer of the filing cabinet in the study. "
        "The solicitor is Sam Example at Example Legal, 8 Sample Street, Parramatta NSW 2150. "
        "Phone 02 0000 0000. The executor is Jordan Example (0400 000 001).\n\n"
        "The house title, the rates notices, and last year's tax return are in the same drawer, "
        "behind the will. The spare house key is in the tin on the top shelf of the hall cupboard. "
        "The car is registered to Alex Example. The registration papers are in the glove box.\n\n"
        "If a website asks for a recovery code that is not printed on its own line, this one belongs "
        "to the personal email account. Type it as one block with no spaces:\n"
        "ABCD-EFGH-IJKL-MNOP-QRST-UVWX\n\n"
        "The computer in the study is the one that has Bitwarden on it. Please do not throw "
        "the computer away until someone has copied the photos off it."
    )
    items = [
        item(
            "Everyday bank",
            1,
            "banking",
            id=SENTINEL_ID,
            login=login(
                "alex@example.com",
                "c0astal-Lamp-1",
                uris=[
                    {"match": None, "uri": "https://everyday-bank.example/login"},
                    {"match": None, "uri": "https://www.everyday-bank.example/app"},
                ],
            ),
            notes="Debit card is in the blue wallet. The branch is Parramatta.",
            fields=[
                {"name": "Account number", "value": "0123456789", "type": 1, "linkedId": None},
                {"name": "PIN", "value": "9031", "type": 1, "linkedId": None},
                {"name": "Paperless statements", "value": "true", "type": 2, "linkedId": None},
                {"name": "", "value": "", "type": 0, "linkedId": None},
                {"name": "Nickname", "value": "", "type": 0, "linkedId": None},
            ],
        ),
        item(
            "Savings",
            1,
            "banking",
            login=login("alex@example.com", "savings-horse-staple", "https://everyday-bank.example/savings"),
            notes="This one is for the rainy-day money. Leave it alone unless the everyday account is empty.",
        ),
        item(
            "Credit card login",
            1,
            "banking",
            login=login(
                "alex@example.com",
                "Card-Portal-2026",
                "https://cards.everyday-bank.example",
                totp="JBSWY3DPEHPK3PXP",
            ),
            notes="The card itself is listed under Personal.",
        ),
        item(
            "Home loan",
            1,
            "banking",
            login=login("alex.example", "offset-account-lamp", "https://homeloan.everyday-bank.example"),
            fields=[{"name": "Loan number", "value": "HL-44021", "type": 0, "linkedId": None}],
            notes="Offset account is the everyday bank account. The repayments come out on the 15th.",
        ),
        item(
            "Personal email",
            1,
            "email",
            login=login(
                "alex@example.com",
                "correct-horse-battery-staple",
                "https://mail.example",
                totp=(
                    "otpauth://totp/Mail:alex@example.com?secret=GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
                    "&issuer=Mail&algorithm=SHA1&digits=6&period=30"
                ),
            ),
            notes="This is the address banks and government sites send mail to. Keep it.",
        ),
        item(
            "Family email",
            1,
            "email",
            login=login("family@example.com", "shared-inbox-example", "https://mail.example"),
            notes="Jordan knows this one too. It is used for school newsletters.",
        ),
        item(
            "Tax office",
            1,
            "government",
            login=login(
                "alex@example.com",
                "tax-folder-harbour",
                "https://taxoffice.example/login?token=SECRETTOKEN-IN-URL",
                totp="KRSXG5CTMVRXEZLUKN2XEZJO",
            ),
            notes="Linked to the personal email. The tax file number is on the identity page.",
        ),
        item(
            "Health fund",
            1,
            "health",
            login=login("alex@example.com", "healthy-parrot-example", "https://healthfund.example"),
            fields=[{"name": "Member number", "value": "HF00991", "type": 0, "linkedId": None}],
        ),
        item(
            "Services account",
            1,
            "government",
            login=login("alex@example.com", "service-nsw-sample", "https://services.example"),
            notes="Driver licence renewals and the car registration.",
        ),
        item(
            "Electricity",
            1,
            "home",
            login=login("alex@example.com", "kettle-and-lamp", "https://power.example"),
            fields=[{"name": "Account number", "value": "E-100200", "type": 1, "linkedId": None}],
            notes="Bills are paperless. They arrive at the personal email.",
        ),
        item(
            "Home internet",
            1,
            "home",
            login=login("alex@example.com", "Nbn-Router-Example-88", "https://internet.example"),
            notes="The modem is in the hall cupboard. The Wi-Fi password is the Lounge Wi-Fi item.",
        ),
        item(
            "Council rates",
            1,
            "home",
            login=login("alex@example.com", "rates-sample-street", "https://council.example"),
            fields=[{"name": "Assessment number", "value": "445566", "type": 0, "linkedId": None}],
        ),
        item(
            "Lounge Wi-Fi",
            1,
            "home",
            login=login("admin", "blue parrot 19", "http://192.168.1.1"),
            notes="The network name is ExampleHouse. The password has two spaces in it.",
        ),
        item(
            "Family doctor",
            1,
            "health",
            login=login(None, None, "https://clinic.example"),
            notes="Dr Example, 14 Sample Street, Parramatta. Phone 02 0000 0000. Medicare card is in the blue wallet.",
            fields=[{"name": "Patient number", "value": "P-19", "type": 0, "linkedId": None}],
        ),
        item(
            "Chemist",
            1,
            "health",
            login=login("alex@example.com", "script-repeat-example", "https://chemist.example"),
        ),
        item(
            "Groceries",
            1,
            "shopping",
            login=login("alex@example.com", "weekly-shop-example", "https://groceries.example"),
        ),
        item(
            "Online shop",
            1,
            "shopping",
            login=login("alex@example.com", "fresh-cart-2026", "https://shop.example"),
            passwordHistory=[
                {"lastUsedDate": "2024-03-03T01:00:00.000Z", "password": "OLD-PASSWORD-SHOULD-BE-HIDDEN-BY-DEFAULT"},
                {"lastUsedDate": "2022-11-01T01:00:00.000Z", "password": "even-older-cart"},
            ],
        ),
        item(
            "Superannuation",
            1,
            "money",
            login=login("alex@example.com", "super-sample-fund", "https://superfund.example"),
            fields=[
                {"name": "Member login", "value": None, "type": 3, "linkedId": 100},
                {"name": "Member number", "value": "SUP-3001", "type": 0, "linkedId": None},
            ],
            notes="The fund is Example Super. Statements are emailed.",
        ),
        item(
            "Work email",
            1,
            "work",
            login=login("alex.example", "work-inbox-sample", "https://work.example/mail"),
        ),
        item(
            "Work VPN",
            1,
            "work",
            login=login("alex.example", "Q7x9mK2pL0nR8tW3!OqI1", "https://vpn.work.example"),
            notes="Only needed for the work laptop.",
        ),
        item(
            "Home server",
            5,
            "work",
            sshKey={
                "privateKey": PRIVATE_KEY.strip() + "\n",
                "publicKey": PUBLIC_KEY,
                "keyFingerprint": FINGERPRINT,
            },
            notes="The little computer in the study cupboard. The comment on the key says it is a fake sample.",
        ),
        item(
            "Airline points",
            1,
            "travel",
            login=login(
                "alex@example.com",
                "window-seat-example",
                "https://airline.example",
                totp="MFRGGZDFMZTWQ2LK",
            ),
            fields=[{"name": "Membership number", "value": "EX123456", "type": 0, "linkedId": None}],
        ),
        item(
            "Alex Example",
            4,
            "personal",
            identity={
                "title": "Mx",
                "firstName": "Alex",
                "middleName": "Jane",
                "lastName": "Example",
                "address1": "12 Sample Street",
                "address2": None,
                "address3": None,
                "city": "Parramatta",
                "state": "NSW",
                "postalCode": "2150",
                "country": "Australia",
                "company": None,
                "email": "alex@example.com",
                "phone": "0400 000 000",
                "ssn": "000 000 000",
                "username": "alex@example.com",
                "passportNumber": "PA0000000",
                "licenseNumber": "EXAMPLE12345",
            },
        ),
        item(
            "Everyday debit",
            3,
            "personal",
            card={
                "cardholderName": "Alex Example",
                "brand": "Visa",
                "number": "4111111111111111",
                "expMonth": "4",
                "expYear": "2028",
                "code": "123",
            },
            notes="This is a made-up test card number, not a real card.",
        ),
        item(
            "Where important papers are",
            2,
            "personal",
            secureNote={"type": 0},
            notes=papers,
        ),
        item(
            "Solicitor and the will",
            2,
            "personal",
            secureNote={"type": 0},
            notes=(
                "Call Sam Example at Example Legal before you do anything with the house. "
                "The will names Jordan Example as executor. A copy of the will is also with "
                "the solicitor. Do not rely on an old photocopy in the kitchen drawer."
            ),
        ),
        item(
            "Phone account",
            1,
            "personal",
            login=login(
                "alex@example.com",
                "phone-account-sample",
                "https://phone-account.example",
                totp="JBSWY3DPEHPK3PXP",
                fido=[
                    {
                        "credentialId": "FAKE-CREDENTIAL-NOT-A-KEY",
                        "keyValue": "THIS-PRIVATE-KEY-MATERIAL-MUST-NOT-BE-PRINTED",
                        "rpId": "phone-account.example",
                        "rpName": "Phone account",
                        "userName": "alex@example.com",
                    }
                ],
            ),
            notes="Used for the phone and the photos.",
        ),
        item(
            "Old forum",
            1,
            "shopping",
            login={
                "uris": [{"match": None, "uri": ""}],
                "username": None,
                "password": "",
                "totp": None,
                "fido2Credentials": [],
            },
            notes=None,
            fields=[{"name": "Rank", "value": None, "type": 0, "linkedId": None}],
        ),
        item(
            "Shed alarm",
            2,
            None,
            secureNote={"type": 0},
            notes="The code is 2580. The keypad is inside the back door, on the left.",
        ),
        item(
            "Neighbour's spare key",
            2,
            None,
            secureNote={"type": 0},
            notes="The spare key to next door is under the pot by their side gate. Ask before using it.",
        ),
        item(
            "Closed streaming account",
            1,
            "shopping",
            deletedDate="2023-01-01T00:00:00.000Z",
            login=login("alex@example.com", "DELETED-ITEM-PASSWORD-SHOULD-NOT-APPEAR", "https://closed.example"),
        ),
    ]
    document = {
        "encrypted": False,
        "passwordProtected": False,
        "folders": folders,
        "items": items,
    }
    destination = Path(__file__).resolve().parent / "sample-bitwarden-export.json"
    destination.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {destination} ({len(items)} items, including one in the rubbish bin)")


if __name__ == "__main__":
    main()
