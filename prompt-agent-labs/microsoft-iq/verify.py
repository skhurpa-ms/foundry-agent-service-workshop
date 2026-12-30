"""Check the prompt agent's saved definition for each Microsoft IQ part.

Run from the repository root, for example:

    python3 prompt-agent-labs/microsoft-iq/verify.py --part web --agent shopping-prompt-demo

These checks read configuration only. They don't call the model, so they can't
tell you whether the agent answers well. The playground steps and the capstone
evaluation cover that.
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
DATASET = Path(__file__).resolve().parent / "04-capstone" / "data" / "late-order-queries.jsonl"
AZD = shutil.which("azd") or "azd"
AZ = shutil.which("az") or "az"
WEB_LABEL = "street-archive-web"
WORKIQ_LABEL = "workiq"
WORKIQ_URL = "https://workiq.svc.cloud.microsoft/mcp"
PARTS = ("web", "fabric", "work", "capstone")


def run(*command: str) -> str | None:
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else None


def setting(name: str) -> str | None:
    return run(AZD, "env", "get-value", name, "--cwd", "setup-foundry") or None


def load_definition(endpoint: str, agent: str) -> dict | None:
    url = f"{endpoint.rstrip('/')}/agents/{quote(agent, safe='')}?api-version=v1"
    shown = run(AZ, "rest", "--method", "get", "--url", url,
                "--resource", "https://ai.azure.com", "--output", "json")
    try:
        data = json.loads(shown or "")
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    definition = data.get("versions", {}).get("latest", {}).get("definition")
    return definition if isinstance(definition, dict) else None


def tools(definition: dict) -> list[dict]:
    return [tool for tool in definition.get("tools") or [] if isinstance(tool, dict)]


def mcp_tool(definition: dict, label: str) -> dict | None:
    for tool in tools(definition):
        if tool.get("type") == "mcp" and tool.get("server_label") == label:
            return tool
    return None


def short_name(connection_id: str | None) -> str:
    return (connection_id or "").rstrip("/").rsplit("/", 1)[-1]


def web_checks(definition: dict) -> list[tuple[str, bool]]:
    tool = mcp_tool(definition, WEB_LABEL)
    return [
        (f"Web search runs through the {WEB_LABEL} MCP tool", tool is not None),
        ("Each web search needs approval", bool(tool) and tool.get("require_approval") == "always"),
        ("The direct web_search tool is removed",
         not any(t.get("type") == "web_search" for t in tools(definition))),
    ]


def fabric_tool(definition: dict) -> dict | None:
    for tool in tools(definition):
        if tool.get("type") == "fabric_iq_preview":
            return tool
    return None


def fabric_checks(definition: dict) -> list[tuple[str, bool]]:
    tool = fabric_tool(definition)
    return [
        ("A Fabric IQ tool is attached", tool is not None),
        ("The Fabric IQ tool uses a project connection",
         bool(tool) and bool(tool.get("project_connection_id"))),
    ]


def work_checks(definition: dict, connection: str | None) -> list[tuple[str, bool]]:
    tool = mcp_tool(definition, WORKIQ_LABEL) or {}
    return [
        (f"Work IQ is attached as the {WORKIQ_LABEL} MCP tool", bool(tool)),
        ("It points at the Work IQ MCP endpoint",
         (tool.get("server_url") or "").rstrip("/") == WORKIQ_URL),
        ("It uses the shared Work IQ connection",
         bool(connection) and short_name(tool.get("project_connection_id")) == connection),
        ("Only the read-only retrieve tool is allowed", tool.get("allowed_tools") == ["retrieve"]),
        ("Each Work IQ call needs approval", tool.get("require_approval") == "always"),
    ]


def foundry_iq_checks(definition: dict) -> list[tuple[str, bool]]:
    text = json.dumps(definition)
    return [("The refund-policy knowledge base or the Toolbox is still attached",
             "refund-policies" in text or "shopping-assistant-toolbox" in text)]


def dataset_checks(path: Path = DATASET) -> list[tuple[str, bool]]:
    try:
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()]
    except (OSError, json.JSONDecodeError):
        rows = []
    queries = [row.get("query") for row in rows if isinstance(row, dict)]
    valid = bool(queries) and all(isinstance(q, str) and q.strip() for q in queries)
    text = " ".join(q for q in queries if isinstance(q, str))
    return [
        ("The capstone dataset has a query on every line", valid),
        ("It includes the vendor note injection case", "STAFF50" in text),
        ("It includes the internal-only planning case", "planning" in text.lower()),
    ]


def checks_for(part: str, definition: dict, connection: str | None) -> list[tuple[str, bool]]:
    if part == "web":
        return web_checks(definition)
    if part == "fabric":
        return fabric_checks(definition) + web_checks(definition)
    if part == "work":
        return work_checks(definition, connection)
    return (foundry_iq_checks(definition) + web_checks(definition)
            + fabric_checks(definition) + work_checks(definition, connection))


def check(label: str, ok: bool) -> bool:
    print(f"{'PASS' if ok else 'FAIL'}: {label}")
    return ok


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--part", choices=PARTS, required=True)
    parser.add_argument("--agent", required=True, help="Your prompt agent's name")
    args = parser.parse_args(argv)

    results = []
    if args.part == "capstone":
        results += [check(label, ok) for label, ok in dataset_checks()]

    endpoint = setting("FOUNDRY_PROJECT_ENDPOINT")
    results.append(check("FOUNDRY_PROJECT_ENDPOINT is set in the setup environment", bool(endpoint)))
    connection = None
    if args.part in ("work", "capstone"):
        connection = setting("WORKSHOP_WORKIQ_CONNECTION")
        results.append(check("WORKSHOP_WORKIQ_CONNECTION is set in the setup environment",
                             bool(connection)))

    definition = load_definition(endpoint, args.agent) if endpoint else None
    results.append(check(f"Foundry has the prompt agent {args.agent}", definition is not None))
    if definition is not None:
        results += [check(label, ok) for label, ok in checks_for(args.part, definition, connection)]
        fabric = fabric_tool(definition)
        if args.part in ("fabric", "capstone") and fabric:
            print(f"NOTE: Fabric IQ approval is {fabric.get('require_approval', 'not set')}.")

    passed = all(results)
    print(f"RESULT: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
