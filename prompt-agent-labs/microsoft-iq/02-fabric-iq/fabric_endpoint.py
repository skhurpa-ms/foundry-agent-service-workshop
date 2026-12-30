"""Find the MCP endpoint of your Fabric data agent for a Fabric IQ connection.

Usage: python3 fabric_endpoint.py LAB_ID

Reads FABRIC_WORKSPACE_ID from the setup azd environment, finds the data agent
street-archive-orders-<LAB_ID>, and asks OneLake for its MCP URL and token
audience. It prints IDs and URLs only. Uses the Azure CLI sign-in.
"""

import json
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FABRIC_API = "https://api.fabric.microsoft.com/v1"
ONELAKE_DISCOVERY = "https://onelake.table.fabric.microsoft.com/api/v2"


def run(*command: str) -> str | None:
    try:
        result = subprocess.run(command, capture_output=True, text=True, cwd=ROOT, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def az_get(url: str, resource: str) -> dict | None:
    text = run("az", "rest", "--method", "get", "--url", url, "--resource", resource)
    try:
        return json.loads(text) if text else None
    except json.JSONDecodeError:
        return None


def find_agent(listing: dict | None, name: str) -> dict | None:
    for item in (listing or {}).get("value", []):
        if item.get("displayName") == name:
            return item
    return None


def servers(value: object) -> Iterator[dict]:
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "mcpServers" and isinstance(item, list):
                yield from (server for server in item if isinstance(server, dict))
            else:
                yield from servers(item)
    elif isinstance(value, list):
        for item in value:
            yield from servers(item)


def pick_server(discovery: dict | None, item_id: str) -> tuple[str, str] | None:
    found = []
    for server in servers(discovery or {}):
        url = str(server.get("url") or "")
        audience = str((server.get("auth") or {}).get("audience") or "")
        if url.startswith("https://") and audience:
            found.append((url, audience))
    for url, audience in found:
        if f"/dataagents/{item_id}".lower() in url.lower():
            return url, audience
    return found[0] if len(found) == 1 else None


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not argv[0].strip():
        print("Usage: fabric_endpoint.py LAB_ID")
        return 2
    name = f"street-archive-orders-{argv[0].strip()}"
    workspace = run("azd", "env", "get-value", "FABRIC_WORKSPACE_ID", "--cwd", "setup-foundry")
    if not workspace:
        print("FABRIC_WORKSPACE_ID is missing from the setup environment. Ask your facilitator.")
        return 1
    agent = find_agent(az_get(f"{FABRIC_API}/workspaces/{workspace}/dataAgents",
                              "https://api.fabric.microsoft.com"), name)
    if not agent:
        print(f"No data agent named {name} in the workshop workspace, or you can't open it.")
        return 1
    discovery = az_get(f"{ONELAKE_DISCOVERY}/{workspace}/{agent['id']}/endpoints",
                       "https://storage.azure.com")
    server = pick_server(discovery, agent["id"])
    if not server:
        print(f"{name} has no MCP endpoint yet. Publish it in Fabric and try again.")
        return 1
    print(f"Data agent: {name}")
    print(f"MCP URL: {server[0]}")
    print(f"Audience: {server[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
