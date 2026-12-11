"""Show a website address without the parts that sometimes hide a secret."""

from __future__ import annotations

import urllib.parse


def split_websites(uris: list[str]) -> tuple[str, str, list[str]]:
    """Return (domain, path, other domains).

    Query strings and fragments are dropped. They sometimes contain a
    one-time reset code. Usernames embedded in the address are not shown
    here; the caller can lift them into the username field.
    """
    hosts: list[str] = []
    path = ""
    for uri in uris:
        host, this_path = _host_and_path(uri)
        if host and host not in hosts:
            hosts.append(host)
        if this_path and not path:
            path = this_path
    if not hosts:
        return "", "", []
    return hosts[0], path, hosts[1:]


def userinfo(uri: str) -> tuple[str | None, str | None]:
    """Username and password embedded in a URL, if any."""
    candidate = uri.strip()
    if "://" not in candidate:
        candidate = "https://" + candidate
    try:
        parsed = urllib.parse.urlparse(candidate)
    except ValueError:
        return None, None
    username = urllib.parse.unquote(parsed.username) if parsed.username else None
    password = urllib.parse.unquote(parsed.password) if parsed.password else None
    return username or None, password or None


def _host_and_path(uri: str) -> tuple[str, str]:
    original = uri.strip()
    if not original or original.lower().startswith("mailto:"):
        if original.lower().startswith("mailto:"):
            return original[7:], ""
        return "", ""
    candidate = original if "://" in original else "https://" + original
    try:
        parsed = urllib.parse.urlparse(candidate)
    except ValueError:
        return original, ""
    host = parsed.hostname or ""
    if host.lower().startswith("www."):
        host = host[4:]
    path = parsed.path or ""
    if path in {"", "/"}:
        path = ""
    elif len(path) > 90:
        path = path[:87] + "…"
    if not host:
        return "", ""
    return host, path
