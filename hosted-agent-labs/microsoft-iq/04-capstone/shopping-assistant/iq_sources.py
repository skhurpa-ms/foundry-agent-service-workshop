"""Builds the list of sources the shopping assistant checked in one turn.

The model writes the answer. This module writes the source list, from the tool
results the turn actually got, so the list can't name a source that wasn't used.
It also names any source that was tried and wasn't available, so a partial answer
says it's partial.

It uses only the Python standard library, so its tests run without a model.
"""

from collections.abc import Iterable, Mapping

# Tool name -> how the source is named to the customer.
SOURCES = {
    "lookup_order": "Store order system",
    "refund_policies___knowledge_base_retrieve": "Foundry IQ: refund policy knowledge base",
    "ask_order_history": "Fabric IQ: order and delivery history",
    "search_internal_memos": "Work IQ: staff memos",
    "web_search": "Web IQ: public web search",
}
HEADING = "Sources checked:"

# Tool results that mean the source didn't answer. They come from main.py,
# boundary.py, iq_tools.py, and LangChain's approval middleware.
_UNAVAILABLE = (
    ("SIGN_IN_REQUIRED", "sign-in needed"),
    ("User rejected the tool call", "declined"),
    ("Blocked by the store's", "blocked by the store's boundary"),
    ("Order history isn't available", "not available"),
    ("Internal memos aren't available", "not available"),
    ("No shareable memos found", "nothing shareable found"),
)


def outcome(content: str, status: str | None) -> str | None:
    """Return why a source didn't answer, or None if it did."""
    for prefix, reason in _UNAVAILABLE:
        if content.startswith(prefix):
            return reason
    return "error" if status == "error" else None


def source_lines(results: Iterable[Mapping[str, str | None]]) -> list[str]:
    """Return the source list for one turn's tool results, in first-use order.

    Each result has ``name``, ``content``, and ``status``. A source that answered
    once counts as used, even if another call to it failed.
    """
    used: dict[str, None] = {}
    missed: dict[str, str] = {}
    for result in results:
        label = SOURCES.get(str(result.get("name") or ""))
        if not label:
            continue
        reason = outcome(str(result.get("content") or ""), result.get("status"))
        if reason is None:
            used[label] = None
            missed.pop(label, None)
        elif label not in used:
            missed.setdefault(label, reason)
    if not used and not missed:
        return []
    lines = [HEADING, *(f"- {label}" for label in used)]
    lines += [f"- {label} ({reason}, not used)" for label, reason in missed.items()]
    return lines


def with_sources(answer: str, lines: list[str]) -> str:
    """Append the source list, replacing one the model may have written itself."""
    if not lines:
        return answer
    body = answer.split(HEADING, 1)[0].rstrip()
    return f"{body}\n\n" + "\n".join(lines)
