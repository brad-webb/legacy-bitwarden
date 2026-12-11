"""Read a Bitwarden TOTP field. No codes are generated and nothing is fetched."""

from __future__ import annotations

import urllib.parse
from dataclasses import dataclass


@dataclass
class TotpInfo:
    secret: str
    digits: int
    period: int
    algorithm: str
    kind: str  # "totp" or "steam"
    otpauth: str | None
    summary: str


def parse_totp(raw: str, account: str, issuer_hint: str = "") -> TotpInfo | None:
    text = raw.strip()
    if not text:
        return None
    lowered = text.lower()
    if lowered.startswith("steam:") or lowered.startswith("steam://"):
        secret = text.split(":", 1)[1].strip().lstrip("/")
        if not secret:
            return None
        return TotpInfo(
            secret=secret,
            digits=5,
            period=30,
            algorithm="SHA1",
            kind="steam",
            otpauth=None,
            summary=(
                "Steam Guard key. The Steam app makes 5-character codes from it. "
                "A normal authenticator app will not."
            ),
        )
    if lowered.startswith("otpauth://"):
        return _from_otpauth(text, account, issuer_hint)
    secret = "".join(text.split())
    if not secret:
        return None
    issuer = issuer_hint or account or "Account"
    return TotpInfo(
        secret=secret,
        digits=6,
        period=30,
        algorithm="SHA1",
        kind="totp",
        otpauth=_build_otpauth(secret, issuer, account or issuer, 6, 30, "SHA1"),
        summary="A phone app turns this key into a 6-digit code every 30 seconds.",
    )


def _from_otpauth(uri: str, account: str, issuer_hint: str) -> TotpInfo | None:
    parsed = urllib.parse.urlparse(uri)
    query = urllib.parse.parse_qs(parsed.query)
    secret = "".join(query.get("secret", [""])[0].split())
    if not secret:
        return None
    digits = _positive_int(query.get("digits", ["6"])[0], 6)
    period = _positive_int(query.get("period", ["30"])[0], 30)
    algorithm = (query.get("algorithm", ["SHA1"])[0] or "SHA1").upper()
    kind = "steam" if parsed.netloc.lower() == "steam" else "totp"
    if kind == "steam":
        summary = (
            "Steam Guard key. The Steam app makes 5-character codes from it. "
            "A normal authenticator app will not."
        )
        otpauth = None
    else:
        summary = _summary(digits, period, algorithm)
        otpauth = uri
    return TotpInfo(
        secret=secret,
        digits=digits,
        period=period,
        algorithm=algorithm,
        kind=kind,
        otpauth=otpauth,
        summary=summary,
    )


def _summary(digits: int, period: int, algorithm: str) -> str:
    if digits == 6 and period == 30 and algorithm.upper() in {"SHA1", "SHA-1"}:
        return "A phone app turns this key into a 6-digit code every 30 seconds."
    algo = ""
    if algorithm.upper() not in {"SHA1", "SHA-1"}:
        algo = f" ({algorithm.upper()})"
    return (
        f"A phone app turns this key into a {digits}-digit code "
        f"every {period} seconds{algo}."
    )


def _build_otpauth(
    secret: str, issuer: str, account: str, digits: int, period: int, algorithm: str
) -> str:
    label_account = account or issuer or "Account"
    label = issuer + ":" + label_account if issuer else label_account
    query = urllib.parse.urlencode(
        {
            "secret": secret,
            "issuer": issuer or label_account,
            "digits": str(digits),
            "period": str(period),
            "algorithm": algorithm,
        }
    )
    return "otpauth://totp/" + urllib.parse.quote(label, safe="") + "?" + query


def _positive_int(value: str, default: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return number if number > 0 else default
