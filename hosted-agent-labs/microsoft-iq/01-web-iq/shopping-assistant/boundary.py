"""Checks what the shopping assistant sends to the public web.

Web IQ runs outside the store. Anything in a web search query leaves the store, so
this module decides, in code, what a query may contain. The system prompt asks the
model to keep queries clean; this check is what enforces it.

It uses only the Python standard library, so its tests run without Azure or a model.
"""

import ipaddress
import re
from collections.abc import Iterable, Mapping

# Tools whose arguments leave the store.
WEB_TOOLS = frozenset({"web_search"})

# Each rule names what it found, so the model can rewrite the query.
_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("an order number", re.compile(r"\bORD-?\d{3,}\b", re.IGNORECASE)),
    ("an email address", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    (
        "a phone number",
        re.compile(r"(?<![\w-])(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?![\w-])"),
    ),
    ("a payment card number", re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")),
    (
        "an amount of money",
        re.compile(
            r"[$€£]\s?\d|\b\d+(?:[.,]\d{1,2})?\s?(?:USD|EUR|GBP|dollars?|cents?)\b",
            re.IGNORECASE,
        ),
    ),
)

_HOST = re.compile(
    r"(?:https?://)?(?P<host>localhost|[\w-]+(?:\.[\w-]+)+|\d{1,3}(?:\.\d{1,3}){3})",
    re.IGNORECASE,
)
_PRIVATE_SUFFIXES = (".internal", ".local", ".lan", ".corp", ".home", ".localdomain")


def _private_host(text: str) -> bool:
    for match in _HOST.finditer(text):
        host = match.group("host").lower()
        if host == "localhost" or host.endswith(_PRIVATE_SUFFIXES):
            return True
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            continue
        if not address.is_global:
            return True
    return False


def _strings(value: object) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)


def findings(text: str, private_terms: Iterable[str] = ()) -> list[str]:
    """Return what in ``text`` must not leave the store, or an empty list."""
    found = [label for label, pattern in _RULES if pattern.search(text)]
    if _private_host(text):
        found.append("a private network address")
    lowered = text.casefold()
    if any(term.strip() and term.strip().casefold() in lowered for term in private_terms):
        found.append("a detail the customer shared")
    return found


def blocked_reason(tool_call: Mapping[str, object], private_terms: Iterable[str] = ()) -> str | None:
    """Return why a web tool call must not run, or None if it may run.

    Calls to tools outside ``WEB_TOOLS`` are never blocked here.
    """
    if tool_call.get("name") not in WEB_TOOLS:
        return None
    terms = list(private_terms)
    found: list[str] = []
    for text in _strings(tool_call.get("args") or {}):
        found += [item for item in findings(text, terms) if item not in found]
    if not found:
        return None
    return (
        "Blocked by the store's web boundary: the search contained "
        + ", ".join(found)
        + ". Nothing was sent. Rewrite the search with only general product or "
        "care terms, or answer without the web."
    )
