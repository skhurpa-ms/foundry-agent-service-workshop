"""Connect the facilitator's Work IQ connection to a toolbox for your agent.

The facilitator creates one Work IQ connection for the whole workshop. This script
checks it, then publishes a toolbox with one read-only Work IQ tool, retrieve, and
saves the toolbox name and the memo site in your azd environment. It prints names
and versions, never tokens or secrets.

Run it from the repository root after README step 1:
    uv run python hosted-agent-labs/microsoft-iq/03-work-iq/connect_work_iq.py
"""

import json
import shutil
import subprocess
import sys
from urllib.parse import quote, urlsplit

ARM = "https://management.azure.com"
CONNECTION_API = "2026-11-01"
WORK_IQ_MCP = "https://workiq.svc.cloud.microsoft/mcp"
SERVER_LABEL = "workiq"
ALLOWED_TOOLS = ["retrieve"]
AUTH_TYPES = ("OAuth2", "AgentOnBehalfOfUser")
AZ = shutil.which("az") or "az"
AZD = shutil.which("azd") or "azd"


def names(lab_id: str) -> dict[str, str]:
    return {"toolbox": f"street-archive-work-iq-{lab_id}"}


def azd_value(name: str, cwd: str | None = None) -> str:
    command = [AZD, "env", "get-value", name] + (["--cwd", cwd] if cwd else [])
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else ""


def get_connection(project_id: str, name: str) -> dict | None:
    url = f"{ARM}{project_id}/connections/{quote(name)}?api-version={CONNECTION_API}"
    result = subprocess.run(
        [AZ, "rest", "--method", "GET", "--url", url, "--resource", ARM, "--output", "json"],
        capture_output=True, text=True, check=False,
    )
    if result.returncode or not result.stdout.strip():
        return None
    return json.loads(result.stdout)


def connection_problem(connection: dict | None) -> str | None:
    """Say what's wrong with the facilitator's connection, or None if it fits this lab."""
    if not connection or not connection.get("id"):
        return "The project has no connection with that name. Ask your facilitator."
    properties = connection.get("properties") or {}
    target = str(properties.get("target") or "").rstrip("/")
    if target != WORK_IQ_MCP:
        return f"The connection doesn't point at the Work IQ MCP server ({WORK_IQ_MCP})."
    if properties.get("authType") not in AUTH_TYPES:
        return ("The connection must act for the signed-in user (OAuth2 or "
                "AgentOnBehalfOfUser). Ask your facilitator.")
    return None


def site_problem(site: str) -> str | None:
    parts = urlsplit(site)
    if parts.scheme != "https" or not parts.netloc.endswith(".sharepoint.com"):
        return "WORKSHOP_WORKIQ_SITE_URL must be an https://<tenant>.sharepoint.com site URL."
    if "/sites/" not in parts.path and "/teams/" not in parts.path:
        return "WORKSHOP_WORKIQ_SITE_URL must point at one site, such as .../sites/street-archive-ops."
    return None


def same_tool(tool: object, connection_id: str) -> bool:
    get = tool.get if isinstance(tool, dict) else lambda key: getattr(tool, key, None)
    return (get("type") == "mcp" and get("project_connection_id") == connection_id
            and get("server_url") == WORK_IQ_MCP
            and list(get("allowed_tools") or []) == ALLOWED_TOOLS)


def current_version(project, toolbox: str, connection_id: str) -> str | None:
    """Return the default version if it already matches, so reruns add nothing."""
    from azure.core.exceptions import ResourceNotFoundError

    try:
        default = project.toolboxes.get(toolbox).default_version
        tools = project.toolboxes.get_version(toolbox, default).tools
    except ResourceNotFoundError:
        return None
    return default if len(tools) == 1 and same_tool(tools[0], connection_id) else None


def main() -> int:
    lab_id = azd_value("LAB_ID")
    project_id = azd_value("AZURE_AI_PROJECT_ID")
    endpoint = azd_value("FOUNDRY_PROJECT_ENDPOINT")
    connection_name = azd_value("WORKSHOP_WORKIQ_CONNECTION", "setup-foundry")
    site = azd_value("WORKSHOP_WORKIQ_SITE_URL", "setup-foundry")
    missing = [name for name, value in (
        ("LAB_ID", lab_id), ("AZURE_AI_PROJECT_ID", project_id),
        ("FOUNDRY_PROJECT_ENDPOINT", endpoint),
        ("WORKSHOP_WORKIQ_CONNECTION", connection_name), ("WORKSHOP_WORKIQ_SITE_URL", site),
    ) if not value]
    if missing:
        print(f"Missing settings: {', '.join(missing)}. The WORKSHOP_ settings come from your "
              "facilitator's setup. Run this from the repository root.")
        return 1
    problem = site_problem(site)
    if problem:
        print(problem)
        return 1
    wanted = names(lab_id)

    connection = get_connection(project_id, connection_name)
    problem = connection_problem(connection)
    if problem:
        print(f"Connection {connection_name}: {problem}")
        return 1
    auth = connection["properties"]["authType"]
    print(f"Connection: {connection_name} ({auth}, acts for the signed-in user)")

    from azure.ai.projects import AIProjectClient
    from azure.ai.projects.models import MCPToolboxTool
    from azure.identity import DefaultAzureCredential

    # allowed_tools keeps the toolbox read-only: the Work IQ server has write tools
    # too, and the toolbox never lists them.
    tool = MCPToolboxTool(
        server_label=SERVER_LABEL, server_url=WORK_IQ_MCP,
        project_connection_id=connection["id"], allowed_tools=ALLOWED_TOOLS,
        require_approval="never",
    )
    with AIProjectClient(endpoint=endpoint, credential=DefaultAzureCredential()) as project:
        version = current_version(project, wanted["toolbox"], connection["id"])
        if version:
            print(f"Toolbox: {wanted['toolbox']} version {version} is already current")
        else:
            created = project.toolboxes.create_version(
                wanted["toolbox"], tools=[tool],
                description="Street Archive internal memos through Work IQ, read-only.",
            )
            default = project.toolboxes.get(wanted["toolbox"]).default_version
            if default != created.version:
                project.toolboxes.update(wanted["toolbox"], default_version=created.version)
            print(f"Toolbox: {wanted['toolbox']} version {created.version} is the default")

    for name, value in (("WORK_IQ_TOOLBOX_NAME", wanted["toolbox"]), ("WORK_IQ_SITE_URL", site)):
        saved = subprocess.run([AZD, "env", "set", name, value],
                               capture_output=True, text=True, check=False)
        if saved.returncode:
            print(f"Couldn't save {name} in the azd environment.")
            return 1
    print("Saved WORK_IQ_TOOLBOX_NAME and WORK_IQ_SITE_URL in the root azd environment.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
