"""Bring a setup-only environment to the end state of Lab 04 (Memory).

The Microsoft IQ add-on parts start where Lab 04 ends. This script checks each
piece of that state and, with --apply, makes the missing pieces with the same
commands and lab scripts the hosted-agent labs use. Without --apply it only
reads state and prints the plan.

Run it from the repository root:

    python3 hosted-agent-labs/microsoft-iq/catch_up.py            # plan only
    python3 hosted-agent-labs/microsoft-iq/catch_up.py --apply    # make changes

It never prints setting values. Settings are reported as set or missing.
"""

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, NamedTuple

ROOT = Path(__file__).resolve().parents[2]
SETUP_DIR = "setup-foundry"
sys.path.insert(0, str(ROOT / SETUP_DIR))
from setup_foundry.shared import FOUNDRY_USER_ROLE_ID, HOSTED_AGENT_REGIONS  # noqa: E402

AZ = shutil.which("az") or "az"
AZD = shutil.which("azd") or "azd"
UV = shutil.which("uv") or "uv"

INIT_SOURCE = "hosted-agent-labs/01-hosted-agent/02-deploy-to-foundry-agents/shopping-assistant"
AGENT_FOLDER = "hosted-agent-labs/04-memory/shopping-assistant"
EARLIER_FOLDERS = (
    INIT_SOURCE,
    "hosted-agent-labs/02-observability-and-evals/02-evals/shopping-assistant",
    "hosted-agent-labs/03-tools-toolbox/01-foundry-iq/shopping-assistant",
    "hosted-agent-labs/03-tools-toolbox/02-mcp/shopping-assistant",
    "hosted-agent-labs/03-tools-toolbox/03-web-api/shopping-assistant",
    "hosted-agent-labs/03-tools-toolbox/04-toolbox/shopping-assistant",
    AGENT_FOLDER,
)
TOOLBOX_LAB = "hosted-agent-labs/03-tools-toolbox/04-toolbox"
VERIFY_SCRIPT = "hosted-agent-labs/04-memory/verify.py"

ARM = "https://management.azure.com"
FOUNDRY = "https://ai.azure.com"
GRAPH = "https://graph.microsoft.com/v1.0"
MEMORY_API = "2025-11-15-preview"
DEPLOYMENT_API = "2025-06-01"
MONITORING_PUBLISHER_ROLE_ID = "3913510d-42f4-4e42-8a64-420c390055eb"
SEARCH_INDEX_READER_ROLE_ID = "1407120a-92aa-4202-b7e9-c0e197c71c8f"
ROLE_WAIT_SECONDS = 120

# Names this script may read with `azd env get-value`. None of them is a secret.
# INVENTORY_API_KEY is deliberately absent: the Lab 04 agent uses the Toolbox, which
# holds the key in a project connection, so the key is never read or copied.
READABLE = frozenset({
    "LAB_ID", "FOUNDRY_PROJECT_ENDPOINT", "AZURE_AI_MODEL_DEPLOYMENT_NAME", "FOUNDRY_MODEL",
    "AZURE_AI_PROJECT_ID", "MEMORY_STORE_NAME", "SHOPPING_TOOLBOX_NAME", "AZURE_LOCATION",
    "AZURE_SUBSCRIPTION_ID", "AZURE_RESOURCE_GROUP", "SERVICE_INVENTORYMCP_RESOURCE_NAME",
    "AZURE_AI_SEARCH_ENDPOINT", "AZURE_AI_SEARCH_KNOWLEDGE_BASE", "LAB03_SEARCH_SERVICE_ID",
    "INVENTORY_MCP_URL", "INVENTORY_MCP_AUDIENCE", "INVENTORY_MCP_SP_ID",
    "INVENTORY_MCP_READ_ROLE_ID", "INVENTORY_API_URL",
})
SETUP_REQUIRED = (
    "AZURE_AI_PROJECT_ID", "FOUNDRY_MODEL", "FOUNDRY_PROJECT_ENDPOINT", "AZURE_LOCATION",
    "MEMORY_STORE_NAME", "SHOPPING_TOOLBOX_NAME",
)
# Root setting: setup setting it is copied from.
ROOT_COPIES = {
    "FOUNDRY_PROJECT_ENDPOINT": "FOUNDRY_PROJECT_ENDPOINT",
    "AZURE_AI_MODEL_DEPLOYMENT_NAME": "FOUNDRY_MODEL",
    "SHOPPING_TOOLBOX_NAME": "SHOPPING_TOOLBOX_NAME",
    "MEMORY_STORE_NAME": "MEMORY_STORE_NAME",
    "AZURE_AI_PROJECT_ID": "AZURE_AI_PROJECT_ID",
}
PARITY_COPIES = {
    name: name for name in (
        "AZURE_AI_SEARCH_ENDPOINT", "AZURE_AI_SEARCH_KNOWLEDGE_BASE", "LAB03_SEARCH_SERVICE_ID",
        "INVENTORY_MCP_URL", "INVENTORY_MCP_AUDIENCE", "INVENTORY_API_URL",
    )
}
DROPPED_ENV_PREFIXES = ("AZURE_AI_SEARCH_", "INVENTORY_MCP_", "INVENTORY_API_")
SETUP_HINT = (
    "Run the shared setup first: azd -C setup-foundry up "
    "(see getting-started/03-setting-up-foundry)."
)


class Result(NamedTuple):
    code: int
    out: str
    err: str


def run(*command: str, env: dict | None = None, capture: bool = True) -> Result:
    """Run a command from the repository root. Interactive commands keep the terminal."""
    if not capture:
        result = subprocess.run(command, cwd=ROOT, env=env, check=False)
        return Result(result.returncode, "", "")
    result = subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, text=True, check=False
    )
    return Result(result.returncode, result.stdout.strip(), result.stderr.strip())


def confirm(question: str, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    try:
        answer = input(f"{question} [y/N] ")
    except EOFError:
        return False
    return answer.strip().lower() in {"y", "yes"}


def short_error(result: Result) -> str:
    lines = [line for line in result.err.splitlines() if line.strip()]
    return lines[-1][:300] if lines else f"exit code {result.code}"


def as_json(text: str):
    try:
        return json.loads(text) if text else None
    except json.JSONDecodeError:
        return None


class State:
    """Read-only lookups, cached until something changes."""

    def __init__(self, parity: bool):
        self.parity = parity
        self.cache: dict = {}

    def refresh(self) -> None:
        self.cache.clear()

    def _cached(self, key, load: Callable):
        if key not in self.cache:
            self.cache[key] = load()
        return self.cache[key]

    def setting(self, name: str, setup: bool = False) -> str | None:
        if name not in READABLE:
            raise ValueError(f"{name} isn't on the list of readable settings.")

        def load():
            command = [AZD, "env", "get-value", name]
            if setup:
                command += ["--cwd", SETUP_DIR]
            result = run(*command)
            return result.out if result.code == 0 and result.out else None

        return self._cached(("setting", name, setup), load)

    def az_json(self, *args: str):
        return self._cached(("az", args), lambda: as_json(run(AZ, *args, "--output", "json").out))

    def rest(self, url: str, resource: str | None = None):
        args = ("rest", "--method", "get", "--url", url)
        if resource:
            args += ("--resource", resource)
        return self._cached(("rest", url), lambda: as_json(run(AZ, *args).out))

    def config(self) -> str | None:
        def load():
            path = ROOT / "azure.yaml"
            return path.read_text(encoding="utf-8") if path.exists() else None

        return self._cached("config", load)

    def lab_id(self) -> str | None:
        return self.setting("LAB_ID")

    def agent(self) -> str | None:
        lab_id = self.lab_id()
        return f"shopping-assistant-{lab_id}" if lab_id else None

    def deployed(self) -> dict:
        agent = self.agent()
        if not agent:
            return {}

        def load():
            result = run(AZD, "ai", "agent", "show", agent, "--output", "json")
            found = as_json(result.out) if result.code == 0 else None
            return found if isinstance(found, dict) else {}

        return self._cached("deployed", load)

    def identity(self) -> tuple[str | None, str | None]:
        found = self.deployed().get("instance_identity") or {}
        return found.get("principal_id"), found.get("client_id")

    def toolbox(self) -> tuple[str | None, list[str]]:
        """Return the Toolbox default version and its tool types."""
        endpoint = (self.setting("FOUNDRY_PROJECT_ENDPOINT", setup=True) or "").rstrip("/")
        name = self.setting("SHOPPING_TOOLBOX_NAME", setup=True)
        if not endpoint or not name:
            return None, []
        base = f"{endpoint}/toolboxes/{name}"
        default = (self.rest(f"{base}?api-version=v1", FOUNDRY) or {}).get("default_version")
        if not default:
            return None, []
        version = self.rest(f"{base}/versions/{default}?api-version=v1", FOUNDRY) or {}
        return str(default), [tool.get("type", "") for tool in version.get("tools") or []]

    def has_role(self, principal: str | None, scope: str | None, role_id: str) -> bool:
        if not principal or not scope:
            return False
        found = self.az_json(
            "role", "assignment", "list", "--assignee-object-id", principal,
            "--scope", scope, "--fill-principal-name", "false",
        )
        return isinstance(found, list) and any(
            grant.get("principalId", "").lower() == principal.lower()
            and grant.get("scope", "").rstrip("/").lower() == scope.rstrip("/").lower()
            and grant.get("roleDefinitionId", "").lower().endswith("/" + role_id)
            for grant in found
        )

    def app_insights_id(self) -> str | None:
        def load():
            result = run(AZD, "ai", "connection", "list", "--kind", "app-insights",
                         "--output", "json")
            found = as_json(result.out) if result.code == 0 else None
            if isinstance(found, list) and found and isinstance(found[0], dict):
                return found[0].get("target")
            return None

        return self._cached("app-insights", load)


# azure.yaml -----------------------------------------------------------------


def service_block(lines: list[str], agent: str) -> tuple[int, int] | None:
    header = f"    {agent}:"
    for start, line in enumerate(lines):
        if line.rstrip() == header:
            end = start + 1
            while end < len(lines):
                text = lines[end]
                if text.strip() and len(text) - len(text.lstrip()) <= 4:
                    break
                end += 1
            return start, end
    return None


def service_folder(config: str, agent: str) -> str | None:
    lines = config.splitlines()
    block = service_block(lines, agent)
    if block is None:
        return None
    for line in lines[block[0]:block[1]]:
        found = re.fullmatch(r"\s+project:\s*(\S+)\s*", line)
        if found:
            return found.group(1).strip("'\"").replace("\\", "/").removeprefix("./")
    return None


def to_lab04(config: str, agent: str) -> str | None:
    """Apply the chained azure.yaml edits from Labs 02.2 to 04. Return None if unsafe."""
    if service_folder(config, agent) not in EARLIER_FOLDERS:
        return None
    lines = config.splitlines()
    start, end = service_block(lines, agent)
    block = []
    model = None
    for line in lines[start:end]:
        key = line.strip().split(":", 1)[0]
        if re.fullmatch(r"\s+project:.*", line):
            indent = line[: len(line) - len(line.lstrip())]
            line = f"{indent}project: {AGENT_FOLDER}"
        elif key.startswith(DROPPED_ENV_PREFIXES) or key in {
            "MEMORY_STORE_NAME", "SHOPPING_TOOLBOX_NAME"
        }:
            continue
        block.append(line)
        if key == "AZURE_AI_MODEL_DEPLOYMENT_NAME":
            model = len(block)
            indent = line[: len(line) - len(line.lstrip())]
    if model is None:
        return None
    block[model:model] = [
        f"{indent}MEMORY_STORE_NAME: ${{MEMORY_STORE_NAME}}",
        f"{indent}SHOPPING_TOOLBOX_NAME: ${{SHOPPING_TOOLBOX_NAME}}",
    ]
    updated = "\n".join([*lines[:start], *block, *lines[end:]])
    return updated + "\n" if config.endswith("\n") else updated


def config_is_lab04(state: State) -> bool:
    config, agent = state.config(), state.agent()
    return bool(config and agent) and service_folder(config, agent) == AGENT_FOLDER and (
        to_lab04(config, agent) == config
    )


# Steps ----------------------------------------------------------------------


class Step(NamedTuple):
    title: str
    detect: Callable[[State], bool]
    apply: Callable[[State, argparse.Namespace], bool]
    gated: bool = False
    parity: bool = False
    role: bool = False


def detect_project(state: State) -> bool:
    config, agent = state.config(), state.agent()
    return bool(config and agent) and service_block(config.splitlines(), agent) is not None


def apply_project(state: State, args: argparse.Namespace) -> bool:
    config = state.config() or ""
    lab_id = state.lab_id()
    if not lab_id:
        # Reuse an agent service that's already in azure.yaml instead of creating another.
        found = sorted(set(re.findall(r"^    shopping-assistant-(\d{4}):\s*$", config, re.M)))
        if len(found) > 1:
            print("  azure.yaml has more than one shopping-assistant service. "
                  "Set LAB_ID yourself with azd env set LAB_ID <id>, then rerun.")
            return False
        if found:
            lab_id = found[0]
    if not lab_id:
        lab_id = str(secrets.randbelow(9000) + 1000)
    if service_block(config.splitlines(), f"shopping-assistant-{lab_id}") is None:
        print(f"  Running azd ai agent init for shopping-assistant-{lab_id} (Lab 01.2 step 2).")
        print("  If azd asks, choose Remote build and Use an existing model deployment.")
        command = [
            AZD, "ai", "agent", "init", "--src", INIT_SOURCE,
            "--deploy-mode", "code", "--runtime", "python_3_14", "--entry-point", "main.py",
            "--agent-name", f"shopping-assistant-{lab_id}", "--protocol", "responses",
            "--project-id", state.setting("AZURE_AI_PROJECT_ID", setup=True),
            "--model-deployment", state.setting("FOUNDRY_MODEL", setup=True),
        ]
        if args.environment:
            command += ["--environment", args.environment]
        if args.yes:
            command.append("--no-prompt")
        if run(*command, capture=False).code:
            print("  azd ai agent init failed. Fix the error above and rerun.")
            return False
    if run(AZD, "env", "set", "LAB_ID", lab_id).code:
        print("  Could not save LAB_ID in the root azd environment.")
        return False
    print("  LAB_ID: set")
    return True


def copies(state: State) -> dict[str, str]:
    names = dict(ROOT_COPIES)
    if state.parity:
        names.update(PARITY_COPIES)
    return names


def detect_settings(state: State) -> bool:
    for name, source in copies(state).items():
        value = state.setting(name)
        # Init writes the model name itself, so any value counts for it.
        if not value or (name != "AZURE_AI_MODEL_DEPLOYMENT_NAME"
                         and value != state.setting(source, setup=True)):
            return False
    return True


def apply_settings(state: State, args: argparse.Namespace) -> bool:
    ok = True
    for name, source in copies(state).items():
        current = state.setting(name)
        wanted = state.setting(source, setup=True)
        if current and (name == "AZURE_AI_MODEL_DEPLOYMENT_NAME" or current == wanted):
            print(f"  {name}: set")
            continue
        if not wanted:
            print(f"  {name}: missing in the setup environment")
            ok = False
            continue
        saved = run(AZD, "env", "set", name, wanted).code == 0
        print(f"  {name}: {'set' if saved else 'could not be saved'}")
        ok = ok and saved
    return ok


def apply_config(state: State, args: argparse.Namespace) -> bool:
    config, agent = state.config(), state.agent()
    folder = service_folder(config or "", agent or "")
    updated = to_lab04(config, agent) if config and agent else None
    if updated is None:
        if folder and folder.startswith("hosted-agent-labs/microsoft-iq/"):
            print(f"  azure.yaml already deploys {folder}, which is past Lab 04. "
                  "This script doesn't move it back; change it by hand if you mean to.")
        else:
            print("  The agent service in azure.yaml doesn't look like a lab service "
                  "(unknown project folder or no AZURE_AI_MODEL_DEPLOYMENT_NAME line). "
                  "Fix it by hand.")
        return False
    (ROOT / "azure.yaml").write_text(updated, encoding="utf-8")
    print(f"  azure.yaml: {agent} now deploys {AGENT_FOLDER}")
    print("  with MEMORY_STORE_NAME and SHOPPING_TOOLBOX_NAME, and without direct tool settings.")
    return True


def detect_web_search(state: State) -> bool:
    return "web_search" in state.toolbox()[1]


def apply_web_search(state: State, args: argparse.Namespace) -> bool:
    if not (ROOT / ".venv").exists() and run(UV, "venv", "--python", "3.14", capture=False).code:
        print("  Could not create the root .venv with uv.")
        return False
    requirements = f"{TOOLBOX_LAB}/shopping-assistant/requirements.txt"
    if run(UV, "pip", "install", "-r", requirements, capture=False).code:
        print("  Package installation failed. See getting-started/01-prerequisites.")
        return False
    env = os.environ | {
        "FOUNDRY_PROJECT_ENDPOINT": state.setting("FOUNDRY_PROJECT_ENDPOINT", setup=True) or "",
        "SHOPPING_TOOLBOX_NAME": state.setting("SHOPPING_TOOLBOX_NAME", setup=True) or "",
    }
    result = run(UV, "run", "python", f"{TOOLBOX_LAB}/add_web_search.py", env=env)
    for line in result.out.splitlines():
        print(f"  {line}")
    if result.code:
        print(f"  add_web_search.py failed: {short_error(result)}")
        return False
    if "already includes web search" in result.out:
        return True
    found = re.search(r"(?:Created version|Version) (\S+?):? ", result.out)
    if not found:
        print("  Could not read the new version number from add_web_search.py.")
        return False
    name = state.setting("SHOPPING_TOOLBOX_NAME", setup=True)
    if run(AZD, "ai", "toolbox", "publish", name, found.group(1), capture=False).code:
        print("  azd ai toolbox publish failed.")
        return False
    return True


def deploy(state: State) -> bool:
    agent = state.agent()
    if not agent:
        return False
    if run(AZD, "ai", "agent", "doctor", "--local-only", capture=False).code:
        print("  azd ai agent doctor --local-only reported a failed check. Fix it and rerun.")
        return False
    if run(AZD, "deploy", agent, capture=False).code:
        print(f"  azd deploy {agent} failed.")
        return False
    return True


def detect_identity(state: State) -> bool:
    return all(state.identity())


def apply_identity(state: State, args: argparse.Namespace) -> bool:
    return deploy(state)


def assign_role(principal: str | None, scope: str | None, role: str) -> bool:
    if not principal or not scope:
        print("  The agent identity or the role scope is missing.")
        return False
    result = run(AZ, "role", "assignment", "create", "--assignee-object-id", principal,
                 "--assignee-principal-type", "ServicePrincipal", "--role", role,
                 "--scope", scope, "--output", "none")
    if result.code:
        print(f"  az role assignment create failed: {short_error(result)}")
        print("  You need Owner, Role Based Access Control Administrator, or an equivalent role.")
        return False
    return True


def detect_foundry_user(state: State) -> bool:
    return state.has_role(state.identity()[0], state.setting("AZURE_AI_PROJECT_ID"),
                          FOUNDRY_USER_ROLE_ID)


def apply_foundry_user(state: State, args: argparse.Namespace) -> bool:
    return assign_role(state.identity()[0], state.setting("AZURE_AI_PROJECT_ID"),
                       FOUNDRY_USER_ROLE_ID)


def detect_monitoring(state: State) -> bool:
    return state.has_role(state.identity()[0], state.app_insights_id(),
                          MONITORING_PUBLISHER_ROLE_ID)


def apply_monitoring(state: State, args: argparse.Namespace) -> bool:
    return assign_role(state.identity()[0], state.app_insights_id(),
                       MONITORING_PUBLISHER_ROLE_ID)


def detect_search_reader(state: State) -> bool:
    return state.has_role(state.identity()[0], state.setting("LAB03_SEARCH_SERVICE_ID", setup=True),
                          SEARCH_INDEX_READER_ROLE_ID)


def apply_search_reader(state: State, args: argparse.Namespace) -> bool:
    return assign_role(state.identity()[0], state.setting("LAB03_SEARCH_SERVICE_ID", setup=True),
                       SEARCH_INDEX_READER_ROLE_ID)


def detect_inventory_read(state: State) -> bool:
    principal = state.identity()[0]
    role = state.setting("INVENTORY_MCP_READ_ROLE_ID", setup=True)
    if not principal or not role:
        return False
    found = state.rest(f"{GRAPH}/servicePrincipals/{principal}/appRoleAssignments") or {}
    return any(item.get("appRoleId", "").lower() == role.lower()
               for item in found.get("value") or [])


def apply_inventory_read(state: State, args: argparse.Namespace) -> bool:
    principal = state.identity()[0]
    resource = state.setting("INVENTORY_MCP_SP_ID", setup=True)
    role = state.setting("INVENTORY_MCP_READ_ROLE_ID", setup=True)
    if not principal or not resource or not role:
        print("  The agent identity or an inventory MCP setup setting is missing.")
        return False
    body = json.dumps({"principalId": principal, "resourceId": resource, "appRoleId": role})
    result = run(AZ, "rest", "--method", "post", "--url",
                 f"{GRAPH}/servicePrincipals/{resource}/appRoleAssignedTo",
                 "--body", body, "--output", "none")
    if result.code:
        print(f"  The Inventory.Read grant failed: {short_error(result)}")
        print("  Ask a Cloud Application Administrator or Application Administrator "
              "to run Lab 03.2 step 4 for you.")
        return False
    return True


def detect_mcp_client(state: State) -> bool:
    client = state.identity()[1]
    parts = [state.setting(name, setup=True) for name in (
        "AZURE_SUBSCRIPTION_ID", "AZURE_RESOURCE_GROUP", "SERVICE_INVENTORYMCP_RESOURCE_NAME")]
    if not client or not all(parts):
        return False
    url = (f"{ARM}/subscriptions/{parts[0]}/resourceGroups/{parts[1]}/providers/"
           f"Microsoft.App/containerApps/{parts[2]}/authConfigs/current?api-version=2024-03-01")
    found = state.rest(url) or {}
    try:
        policy = (found["properties"]["identityProviders"]["azureActiveDirectory"]
                  ["validation"].get("defaultAuthorizationPolicy") or {})
    except (KeyError, TypeError, AttributeError):
        return False
    return client.lower() in {str(item).lower() for item in policy.get("allowedApplications") or []}


def apply_mcp_client(state: State, args: argparse.Namespace) -> bool:
    client = state.identity()[1]
    if not client:
        print("  The agent client ID is missing.")
        return False
    env = {key: value for key, value in os.environ.items() if key != "AZURE_ENV_NAME"}
    return run(UV, "run", "python", f"{SETUP_DIR}/hooks.py", "allow-mcp-client", client,
               env=env, capture=False).code == 0


def detect_deployed(state: State) -> bool:
    env = (state.deployed().get("definition") or {}).get("environment_variables") or {}
    return all(
        env.get(name) and env.get(name) == state.setting(name)
        for name in ("MEMORY_STORE_NAME", "SHOPPING_TOOLBOX_NAME")
    )


def apply_deployed(state: State, args: argparse.Namespace) -> bool:
    return deploy(state)


STEPS = (
    Step("Root azd project, LAB_ID, and agent service in azure.yaml (Lab 01.2)",
         detect_project, apply_project),
    Step("Root azd settings copied from setup (Labs 01.2, 03.4, 04)",
         detect_settings, apply_settings),
    Step("azure.yaml deploys the Lab 04 folder with memory and Toolbox settings",
         config_is_lab04, apply_config),
    Step("Toolbox default version includes web_search (Lab 03.4 step 7; shared)",
         detect_web_search, apply_web_search, gated=True),
    Step("Agent is deployed and has an identity (Lab 01.2)",
         detect_identity, apply_identity, gated=True),
    Step("Agent has Foundry User on the project (Lab 04)",
         detect_foundry_user, apply_foundry_user, gated=True, role=True),
    Step("Agent has Monitoring Metrics Publisher on App Insights (Lab 02.1)",
         detect_monitoring, apply_monitoring, gated=True, role=True),
    Step("Agent has Search Index Data Reader on Search (Lab 03.1, parity)",
         detect_search_reader, apply_search_reader, gated=True, parity=True, role=True),
    Step("Agent has Inventory.Read on the inventory MCP app (Lab 03.2, parity)",
         detect_inventory_read, apply_inventory_read, gated=True, parity=True, role=True),
    Step("Inventory MCP server allows the agent client (Lab 03.2, parity)",
         detect_mcp_client, apply_mcp_client, gated=True, parity=True),
    Step("Latest agent version runs the Lab 04 code with memory (Lab 04)",
         detect_deployed, apply_deployed, gated=True),
)


# Prerequisites --------------------------------------------------------------


def prerequisites(state: State) -> list[str]:
    """Return the problems that stop the catch-up before any step."""
    problems = []
    tools = {"azd": AZD, "az": AZ, "uv": UV}
    missing_tools = [name for name, path in tools.items() if not shutil.which(path)]
    if missing_tools:
        return [f"Install {', '.join(missing_tools)} (see getting-started/01-prerequisites)."]
    if run(AZ, "account", "show", "--query", "id", "--output", "tsv").code:
        problems.append("Sign in to the Azure CLI with az login.")
    if run(AZD, "auth", "login", "--check-status").code:
        problems.append("Sign in to azd with azd auth login.")
    if problems:
        return problems
    missing = [name for name in SETUP_REQUIRED if not state.setting(name, setup=True)]
    if missing:
        detail = ", ".join(missing)
        if missing == ["MEMORY_STORE_NAME"]:
            return [f"The setup environment has no {detail}; the memory store isn't ready. "
                    "Rerun azd -C setup-foundry up and check that it prints "
                    "'Memory store: ready'."]
        return [f"The setup environment is missing {detail}. {SETUP_HINT}"]
    location = (state.setting("AZURE_LOCATION", setup=True) or "").lower()
    if location not in HOSTED_AGENT_REGIONS:
        problems.append(f"The setup region {location} doesn't support hosted agents. "
                        "Set up again in a supported region.")
    project_id = state.setting("AZURE_AI_PROJECT_ID", setup=True)
    account = project_id.split("/projects/")[0]
    model = state.setting("FOUNDRY_MODEL", setup=True)
    deployment = state.rest(f"{ARM}{account}/deployments/{model}?api-version={DEPLOYMENT_API}")
    if ((deployment or {}).get("properties") or {}).get("provisioningState") != "Succeeded":
        problems.append("The chat model deployment from setup isn't ready. Rerun setup, or "
                        "check quota in your region.")
    endpoint = state.setting("FOUNDRY_PROJECT_ENDPOINT", setup=True).rstrip("/")
    store = state.setting("MEMORY_STORE_NAME", setup=True)
    found = state.rest(f"{endpoint}/memory_stores/{store}?api-version={MEMORY_API}", FOUNDRY)
    if not found:
        problems.append("The memory store from setup can't be read. Rerun setup and check "
                        "that it prints 'Memory store: ready'.")
    if not state.toolbox()[0]:
        problems.append("The shopping Toolbox from setup can't be read. Rerun setup.")
    return problems


# Main -----------------------------------------------------------------------


def status_lines(state: State, steps) -> list[bool]:
    results = []
    for number, step in enumerate(steps, 1):
        done = step.detect(state)
        note = "" if done or not step.gated else "  (asks first)"
        print(f"  {number:>2}. [{'done ' if done else 'to do'}] {step.title}{note}")
        results.append(done)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="Perform the to-do steps.")
    parser.add_argument("--yes", action="store_true",
                        help="Don't ask before steps that create resources, assign roles, or "
                             "deploy. Also runs azd ai agent init without prompts.")
    parser.add_argument("--parity", action="store_true",
                        help="Also grant the direct tool access from Labs 03.1 and 03.2. The Lab "
                             "04 agent doesn't need it because it reaches tools through the "
                             "Toolbox.")
    parser.add_argument("--verify", action="store_true",
                        help="Run hosted-agent-labs/04-memory/verify.py at the end.")
    parser.add_argument("--no-wait", action="store_true",
                        help="Skip the two-minute wait after a new role assignment.")
    parser.add_argument("--environment", help="Root azd environment name for azd ai agent init.")
    args = parser.parse_args(argv)

    state = State(parity=args.parity)
    steps = [step for step in STEPS if args.parity or not step.parity]
    print("Catch-up to the end of Lab 04 (Memory)")
    print("Prerequisites:")
    problems = prerequisites(state)
    for problem in problems:
        print(f"  FAIL: {problem}")
    if problems:
        print("Nothing was changed.")
        print("RESULT: FAIL")
        return 1
    print("  PASS: tools, sign-in, region, model deployment, memory store, and Toolbox")

    print("Plan:" if not args.apply else "Current state:")
    done = status_lines(state, steps)
    if not args.apply:
        if all(done):
            print("Everything is already at the Lab 04 end state.")
        else:
            print("Dry run: nothing was changed. Rerun with --apply to do the to-do steps.")
    else:
        assigned = False
        for number, step in enumerate(steps, 1):
            state.refresh()
            if step.detect(state):
                continue
            print(f"Step {number}: {step.title}")
            if step.gated and not confirm(
                "  This creates or changes Azure resources. Continue?", args.yes
            ):
                print("  Skipped.")
                continue
            if step is STEPS[-1] and assigned and not args.no_wait:
                print(f"  Waiting {ROLE_WAIT_SECONDS} seconds for the role assignments to apply.")
                time.sleep(ROLE_WAIT_SECONDS)
                assigned = False
            if not step.apply(state, args):
                print("  Stopped. Fix the problem above and rerun; finished steps are kept.")
                break
            assigned = assigned or step.role
        if assigned and not args.no_wait:
            print(f"Waiting {ROLE_WAIT_SECONDS} seconds for the role assignments to apply.")
            time.sleep(ROLE_WAIT_SECONDS)
        state.refresh()
        print("Final state:")
        done = status_lines(state, steps)

    passed = all(done)
    if args.verify:
        print(f"Running {VERIFY_SCRIPT}:")
        passed = run(sys.executable, VERIFY_SCRIPT, capture=False).code == 0 and passed
    print(f"RESULT: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
