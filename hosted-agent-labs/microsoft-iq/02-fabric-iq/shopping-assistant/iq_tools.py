"""Calls per-user toolbox tools (Fabric IQ, Work IQ) as the person in the current request.

Fabric IQ and Work IQ act for the signed-in user. Foundry finds that user from the
hosted request's call ID, which AzureAIProjectToolbox adds to each toolbox request.
So this module loads the toolbox inside each tool call, not once at startup, when
there is no request and no user yet.

The model never sees the toolbox's own tools. It sees small tools defined in
main.py, and those call ``UserToolbox.call`` with arguments that code controls.

It uses only the Python standard library, so its tests run without Azure or LangChain.
"""

import json
import re
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Protocol

# AzureAIProjectToolbox returns a tool with this name when the user must sign in first.
CONSENT_TOOL = "oauth_consent_required"
_CONSENT_URL = re.compile(r"https://consent\.azure-api(?:m|hub)\.net/\S+")


class Tool(Protocol):
    name: str

    async def ainvoke(self, input: Mapping[str, Any]) -> Any: ...


class ToolboxError(RuntimeError):
    """The toolbox didn't have the expected tool. The message is safe to show the model."""


def consent_message(text: str) -> str:
    links = list(dict.fromkeys(_CONSENT_URL.findall(text or "")))
    if not links:
        return ("SIGN_IN_REQUIRED: The customer must sign in before this source can be used, "
                "but no sign-in link was returned. Say the source isn't available right now.")
    return ("SIGN_IN_REQUIRED: Ask the customer to open this link, sign in, and then ask "
            "again. Don't answer from this source until they do.\n" + "\n".join(links))


def pick(tools: list[Tool], suffix: str | None) -> Tool:
    """Choose the toolbox tool to call: the one whose name ends with ``suffix``, or the only one."""
    usable = [tool for tool in tools if tool.name != CONSENT_TOOL]
    if suffix:
        matches = [tool for tool in usable if tool.name == suffix or tool.name.endswith(f"_{suffix}")]
    else:
        matches = usable
    if len(matches) != 1:
        names = ", ".join(sorted(tool.name for tool in usable)) or "none"
        raise ToolboxError(f"The toolbox didn't expose one matching tool. Tools: {names}.")
    return matches[0]


def text_argument(tool: Any) -> str:
    """Return the name of the one required text argument of a single-question tool."""
    schema = getattr(tool, "args_schema", None) or {}
    if not isinstance(schema, Mapping):
        schema = schema.model_json_schema() if hasattr(schema, "model_json_schema") else {}
    properties = schema.get("properties") or {}
    required = schema.get("required") or list(properties)
    text = [name for name in required if (properties.get(name) or {}).get("type", "string") == "string"]
    if len(text) != 1:
        raise ToolboxError(f"Tool {tool.name} doesn't take a single question.")
    return text[0]


def as_text(result: Any) -> str:
    if isinstance(result, str):
        return result
    if isinstance(result, list):
        parts = [item.get("text", "") if isinstance(item, Mapping) else str(item) for item in result]
        return "\n".join(part for part in parts if part)
    try:
        return json.dumps(result, default=str)
    except TypeError:
        return str(result)


class UserToolbox:
    """One per-user toolbox. ``load`` returns its tools for the current request."""

    def __init__(self, load: Callable[[], Awaitable[list[Tool]]]) -> None:
        self._load = load

    async def call(self, suffix: str | None, build_args: Callable[[Tool], Mapping[str, Any]]) -> str:
        tools = await self._load()
        consent = next((tool for tool in tools if tool.name == CONSENT_TOOL), None)
        if consent is not None:
            return consent_message(as_text(await consent.ainvoke({"query": ""})))
        tool = pick(tools, suffix)
        text = as_text(await tool.ainvoke(dict(build_args(tool))))
        if _CONSENT_URL.search(text):
            return consent_message(text)
        return text


def azure_toolbox(name: str, credential: Any) -> UserToolbox:
    """A UserToolbox backed by AzureAIProjectToolbox, which forwards the request's call ID."""
    from langchain_azure_ai.tools import AzureAIProjectToolbox

    toolbox = AzureAIProjectToolbox(toolbox_name=name, credential=credential)
    return UserToolbox(toolbox.aget_tools)
