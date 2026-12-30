"""Connect your published Fabric data agent to Foundry as a Fabric IQ toolbox.

It finds the data agent you published in this lab, discovers its MCP endpoint,
creates a project connection that runs as the signed-in user, and publishes a
toolbox with one Fabric IQ tool. It prints names and versions, never tokens.

Run it from the repository root after README step 1:
    uv run python hosted-agent-labs/microsoft-iq/02-fabric-iq/connect_fabric_iq.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from urllib.parse import quote

FABRIC_API = "https://api.fabric.microsoft.com/v1"
ONELAKE_DISCOVERY = "https://onelake.table.fabric.microsoft.com/api/v2"
ARM = "https://management.azure.com"
CONNECTION_API = "2026-11-01"
POWER_BI_AUDIENCE = "https://analysis.windows.net/powerbi/api"
SERVER_LABEL = "fabriciq"
AZ = shutil.which("az") or "az"
AZD = shutil.which("azd") or "azd"


def names(lab_id: str) -> dict[str, str]:
    return {
        "data_agent": f"street-archive-orders-{lab_id}",
        "connection": f"fabric-iq-{lab_id}",
        "toolbox": f"street-archive-fabric-iq-{lab_id}",
    }


def azd_value(name: str) -> str:
    result = subprocess.run([AZD, "env", "get-value", name], capture_output=True, text=True,
                            check=False)
    return result.stdout.strip() if result.returncode == 0 else ""


def az_rest(method: str, url: str, resource: str, body: dict | None = None) -> dict | None:
    command = [AZ, "rest", "--method", method, "--url", url, "--resource", resource,
               "--output", "json"]
    path = None
    if body is not None:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump(body, handle)
            path = handle.name
        command += ["--body", f"@{path}", "--headers", "Content-Type=application/json"]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
    finally:
        if path:
            os.unlink(path)
    if result.returncode:
        return None
    return json.loads(result.stdout) if result.stdout.strip() else {}


def find_item(listing: dict | None, display_name: str) -> dict | None:
    for item in (listing or {}).get("value", []):
        if item.get("displayName") == display_name:
            return item
    return None


def _servers(value: object) -> Iterator[dict]:
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "mcpServers" and isinstance(item, list):
                yield from (server for server in item if isinstance(server, dict))
            else:
                yield from _servers(item)
    elif isinstance(value, list):
        for item in value:
            yield from _servers(item)


def pick_server(discovery: dict | None, item_id: str) -> tuple[str, str] | None:
    """Return the data agent's hosted MCP URL and audience from the discovery result."""
    candidates = []
    for server in _servers(discovery or {}):
        url = str(server.get("url") or "")
        audience = str((server.get("auth") or {}).get("audience") or "")
        if url.startswith("https://") and audience:
            candidates.append((url, audience))
    for url, audience in candidates:
        if f"/dataagents/{item_id}".lower() in url.lower():
            return url, audience
    return candidates[0] if len(candidates) == 1 else None


def connection_body(url: str, audience: str) -> dict:
    # UserEntraToken: the toolbox calls Fabric as the person using the agent, so
    # Fabric applies that person's access. No secret is stored.
    return {
        "properties": {
            "category": "RemoteTool",
            "authType": "UserEntraToken",
            "target": url,
            "audience": audience or POWER_BI_AUDIENCE,
            "isSharedToAll": True,
            "metadata": {"workshop": "microsoft-iq", "iq": "fabric"},
        }
    }


def same_tool(tool: object, connection_id: str, url: str) -> bool:
    get = tool.get if isinstance(tool, dict) else lambda key: getattr(tool, key, None)
    return (get("type") == "fabric_iq_preview" and get("project_connection_id") == connection_id
            and get("server_url") == url)


def current_version(project, toolbox: str, connection_id: str, url: str) -> str | None:
    """Return the default version if it already points at this data agent, so reruns add nothing."""
    from azure.core.exceptions import ResourceNotFoundError

    try:
        default = project.toolboxes.get(toolbox).default_version
        tools = project.toolboxes.get_version(toolbox, default).tools
    except ResourceNotFoundError:
        return None
    return default if len(tools) == 1 and same_tool(tools[0], connection_id, url) else None


def main() -> int:
    lab_id = azd_value("LAB_ID")
    project_id = azd_value("AZURE_AI_PROJECT_ID")
    endpoint = (os.environ.get("FOUNDRY_PROJECT_ENDPOINT") or azd_value("FOUNDRY_PROJECT_ENDPOINT"))
    workspace = azd_value("FABRIC_WORKSPACE_ID")
    missing = [name for name, value in (
        ("LAB_ID", lab_id), ("AZURE_AI_PROJECT_ID", project_id),
        ("FOUNDRY_PROJECT_ENDPOINT", endpoint), ("FABRIC_WORKSPACE_ID", workspace),
    ) if not value]
    if missing:
        print(f"Missing settings: {', '.join(missing)}. Repeat step 1 in this terminal.")
        return 1
    wanted = names(lab_id)

    listing = az_rest("GET", f"{FABRIC_API}/workspaces/{workspace}/dataAgents",
                      "https://api.fabric.microsoft.com")
    if listing is None:
        print("Couldn't list data agents. Check that you can open the workshop's Fabric "
              "workspace and that az login uses the same account.")
        return 1
    agent = find_item(listing, wanted["data_agent"])
    if not agent:
        print(f"No data agent named {wanted['data_agent']} in the workshop workspace. "
              "Create and publish it in step 3.")
        return 1
    print(f"Data agent: {wanted['data_agent']}")

    discovery = az_rest("GET", f"{ONELAKE_DISCOVERY}/{workspace}/{agent['id']}/endpoints",
                        "https://storage.azure.com")
    server = pick_server(discovery, agent["id"])
    if not server:
        print("The data agent has no hosted MCP endpoint yet. Publish it in the Fabric "
              "portal (step 3), wait a minute, then run this again.")
        return 1
    url, audience = server
    print("Fabric IQ endpoint: found")

    connection = az_rest(
        "PUT",
        f"{ARM}{project_id}/connections/{quote(wanted['connection'])}"
        f"?api-version={CONNECTION_API}",
        ARM,
        connection_body(url, audience),
    )
    if not connection or not connection.get("id"):
        print("Couldn't save the project connection. You need Foundry Project Manager on "
              "the project.")
        return 1
    print(f"Connection: {wanted['connection']} (runs as the signed-in user)")

    from azure.ai.projects import AIProjectClient
    from azure.ai.projects.models import FabricIQPreviewToolboxTool
    from azure.identity import DefaultAzureCredential

    tool = FabricIQPreviewToolboxTool(
        project_connection_id=connection["id"], server_label=SERVER_LABEL, server_url=url,
    )
    with AIProjectClient(endpoint=endpoint, credential=DefaultAzureCredential()) as project:
        version = current_version(project, wanted["toolbox"], connection["id"], url)
        if version:
            print(f"Toolbox: {wanted['toolbox']} version {version} is already current")
        else:
            created = project.toolboxes.create_version(
                wanted["toolbox"], tools=[tool],
                description="Street Archive order and delivery history through Fabric IQ.",
            )
            default = project.toolboxes.get(wanted["toolbox"]).default_version
            if default != created.version:
                project.toolboxes.update(wanted["toolbox"], default_version=created.version)
            print(f"Toolbox: {wanted['toolbox']} version {created.version} is the default")

    saved = subprocess.run([AZD, "env", "set", "FABRIC_IQ_TOOLBOX_NAME", wanted["toolbox"]],
                           capture_output=True, text=True, check=False)
    if saved.returncode:
        print("Couldn't save FABRIC_IQ_TOOLBOX_NAME in the azd environment.")
        return 1
    print("Saved FABRIC_IQ_TOOLBOX_NAME in the root azd environment.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
