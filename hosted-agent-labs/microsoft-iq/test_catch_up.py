import contextlib
import io
import json
import unittest
from unittest.mock import patch

import catch_up

LAB_ID = "4321"
AGENT = f"shopping-assistant-{LAB_ID}"
PROJECT_ID = ("/subscriptions/sub/resourceGroups/rg/providers/"
              "Microsoft.CognitiveServices/accounts/acct/projects/proj")
SETUP = {
    "AZURE_AI_PROJECT_ID": PROJECT_ID,
    "FOUNDRY_MODEL": "gpt-6-luna",
    "FOUNDRY_PROJECT_ENDPOINT": "https://acct.services.ai.azure.com/api/projects/proj",
    "AZURE_LOCATION": "eastus2",
    "MEMORY_STORE_NAME": "shopping-assistant-memory",
    "SHOPPING_TOOLBOX_NAME": "shopping-assistant-toolbox",
    "LAB03_SEARCH_SERVICE_ID": "/subscriptions/sub/resourceGroups/rg/providers/search/s",
    "AZURE_AI_SEARCH_ENDPOINT": "https://search.example",
    "AZURE_AI_SEARCH_KNOWLEDGE_BASE": "refund-policies",
    "INVENTORY_MCP_URL": "https://mcp.example",
    "INVENTORY_MCP_AUDIENCE": "api://tenant/street-archive-inventory-x",
    "INVENTORY_API_URL": "https://api.example",
}
LAB04_ROOT = {
    "LAB_ID": LAB_ID,
    "FOUNDRY_PROJECT_ENDPOINT": SETUP["FOUNDRY_PROJECT_ENDPOINT"],
    "AZURE_AI_MODEL_DEPLOYMENT_NAME": "gpt-6-luna",
    "SHOPPING_TOOLBOX_NAME": SETUP["SHOPPING_TOOLBOX_NAME"],
    "MEMORY_STORE_NAME": SETUP["MEMORY_STORE_NAME"],
    "AZURE_AI_PROJECT_ID": PROJECT_ID,
}
APP_INSIGHTS = "/subscriptions/sub/resourceGroups/rg/providers/microsoft.insights/components/ai"
SECRET = "do-not-print-this-secret-value"
TOOLBOX_ENV = {"SHOPPING_TOOLBOX_NAME": SETUP["SHOPPING_TOOLBOX_NAME"]}


def service(folder: str, env_lines: tuple[str, ...]) -> str:
    env = "".join(f"          {line}\n" for line in env_lines)
    return (
        "name: workshop\nservices:\n"
        f"    {AGENT}:\n"
        f"        project: {folder}\n"
        "        host: azure.ai.agent\n"
        "        language: docker\n"
        "        config:\n"
        "          environment_variables:\n"
        f"{env}"
    )


LAB01_CONFIG = service(catch_up.INIT_SOURCE,
                       ("AZURE_AI_MODEL_DEPLOYMENT_NAME: ${AZURE_AI_MODEL_DEPLOYMENT_NAME}",))
LAB03_3_CONFIG = service(
    "hosted-agent-labs/03-tools-toolbox/03-web-api/shopping-assistant",
    ("AZURE_AI_MODEL_DEPLOYMENT_NAME: ${AZURE_AI_MODEL_DEPLOYMENT_NAME}",
     "AZURE_AI_SEARCH_ENDPOINT: ${AZURE_AI_SEARCH_ENDPOINT}",
     "AZURE_AI_SEARCH_KNOWLEDGE_BASE: ${AZURE_AI_SEARCH_KNOWLEDGE_BASE}",
     "INVENTORY_MCP_URL: ${INVENTORY_MCP_URL}",
     "INVENTORY_MCP_AUDIENCE: ${INVENTORY_MCP_AUDIENCE}",
     "INVENTORY_API_URL: ${INVENTORY_API_URL}",
     "INVENTORY_API_KEY: ${INVENTORY_API_KEY}"),
)
LAB03_4_CONFIG = service(
    "hosted-agent-labs/03-tools-toolbox/04-toolbox/shopping-assistant",
    ("AZURE_AI_MODEL_DEPLOYMENT_NAME: ${AZURE_AI_MODEL_DEPLOYMENT_NAME}",
     "SHOPPING_TOOLBOX_NAME: ${SHOPPING_TOOLBOX_NAME}"),
)
LAB04_CONFIG = service(
    catch_up.AGENT_FOLDER,
    ("AZURE_AI_MODEL_DEPLOYMENT_NAME: ${AZURE_AI_MODEL_DEPLOYMENT_NAME}",
     "MEMORY_STORE_NAME: ${MEMORY_STORE_NAME}",
     "SHOPPING_TOOLBOX_NAME: ${SHOPPING_TOOLBOX_NAME}"),
)


class Fake:
    """A fake Azure environment that records every command."""

    def __init__(self, root=None, config=LAB04_CONFIG, deployed=True, roles=None,
                 web_search=True, setup=None, deployed_env=None):
        self.root = dict(LAB04_ROOT if root is None else root)
        self.setup = dict(SETUP if setup is None else setup)
        self.setup["INVENTORY_API_KEY"] = SECRET
        self.root.setdefault("INVENTORY_API_KEY", SECRET)
        self.config = config
        self.deployed = deployed
        self.roles = set(("foundry", "monitoring") if roles is None else roles)
        self.web_search = web_search
        self.deployed_env = {name: LAB04_ROOT[name] for name in (
            "MEMORY_STORE_NAME", "SHOPPING_TOOLBOX_NAME")} if deployed_env is None else deployed_env
        self.commands = []

    def env(self):
        return self.deployed_env | {"INVENTORY_API_KEY": SECRET}

    def run(self, *command, env=None, capture=True):
        self.commands.append(command)
        ok = catch_up.Result(0, "", "")
        tail = command[1:]
        if tail[:2] == ("env", "get-value"):
            values = self.setup if "--cwd" in tail else self.root
            value = values.get(tail[2])
            return catch_up.Result(0 if value else 1, value or "", "")
        if tail[:2] == ("env", "set"):
            self.root[tail[2]] = tail[3]
            return ok
        if tail[:2] in {("account", "show"), ("auth", "login")}:
            return ok
        if tail[:3] == ("ai", "agent", "show"):
            if not self.deployed:
                return catch_up.Result(1, "", "not found")
            return catch_up.Result(0, json.dumps({
                "instance_identity": {"principal_id": "p-1", "client_id": "c-1"},
                "definition": {"environment_variables": self.env()},
            }), "")
        if tail[:3] == ("ai", "connection", "list"):
            return catch_up.Result(0, json.dumps([{"target": APP_INSIGHTS}]), "")
        if tail[:3] == ("role", "assignment", "list"):
            scope = tail[tail.index("--scope") + 1]
            grants = []
            if "foundry" in self.roles and scope == PROJECT_ID:
                grants.append(catch_up.FOUNDRY_USER_ROLE_ID)
            if "monitoring" in self.roles and scope == APP_INSIGHTS:
                grants.append(catch_up.MONITORING_PUBLISHER_ROLE_ID)
            return catch_up.Result(0, json.dumps([
                {"principalId": "p-1", "scope": scope, "roleDefinitionId": f"/x/{role}"}
                for role in grants
            ]), "")
        if tail[:3] == ("role", "assignment", "create"):
            role = tail[tail.index("--role") + 1]
            self.roles.add({catch_up.FOUNDRY_USER_ROLE_ID: "foundry",
                            catch_up.MONITORING_PUBLISHER_ROLE_ID: "monitoring"}[role])
            return ok
        if tail[:3] == ("rest", "--method", "get"):
            url = tail[tail.index("--url") + 1]
            if "/deployments/" in url:
                body = {"properties": {"provisioningState": "Succeeded"}}
            elif "/memory_stores/" in url:
                body = {"name": "shopping-assistant-memory"}
            elif "/versions/" in url:
                tools = [{"type": "mcp"}, {"type": "openapi"}]
                if self.web_search:
                    tools.append({"type": "web_search"})
                body = {"tools": tools}
            elif "/toolboxes/" in url:
                body = {"default_version": "2" if self.web_search else "1"}
            else:
                raise AssertionError(f"Unexpected URL: {url}")
            return catch_up.Result(0, json.dumps(body), "")
        if tail[:2] == ("deploy", AGENT) or tail[:3] == ("ai", "agent", "doctor"):
            if tail[0] == "deploy":
                self.deployed = True
                self.deployed_env = {name: self.root.get(name) for name in (
                    "MEMORY_STORE_NAME", "SHOPPING_TOOLBOX_NAME")}
            return ok
        if tail[:3] == ("ai", "agent", "init"):
            self.config = LAB01_CONFIG.replace(AGENT, tail[tail.index("--agent-name") + 1])
            self.root.setdefault("FOUNDRY_PROJECT_ENDPOINT", SETUP["FOUNDRY_PROJECT_ENDPOINT"])
            self.root.setdefault("AZURE_AI_MODEL_DEPLOYMENT_NAME", "gpt-6-luna")
            return ok
        if tail[:2] == ("pip", "install"):
            return ok
        if tail[:2] == ("run", "python") and tail[2].endswith("add_web_search.py"):
            return catch_up.Result(0, "Default version 1: mcp, mcp, openapi\n"
                                      "Created version 2: mcp, mcp, openapi, web_search", "")
        if tail[:3] == ("ai", "toolbox", "publish"):
            self.web_search = True
            return ok
        raise AssertionError(f"Unexpected command: {command[:4]}")


class CatchUpTests(unittest.TestCase):
    def setUp(self):
        self.written = []

    def run_main(self, fake, *argv, answers=()):
        replies = iter(answers)

        def ask(prompt):
            return next(replies, "n")

        def read_text(path, encoding=None):
            return fake.config

        def write_text(path, text, encoding=None):
            fake.config = text
            self.written.append(text)

        output = io.StringIO()
        with (
            patch.object(catch_up, "run", side_effect=fake.run),
            patch.object(catch_up.shutil, "which", return_value="/bin/tool"),
            patch.object(catch_up.Path, "exists", lambda path: fake.config is not None),
            patch.object(catch_up.Path, "read_text", read_text),
            patch.object(catch_up.Path, "write_text", write_text),
            patch.object(catch_up.time, "sleep") as sleep,
            patch("builtins.input", side_effect=ask) as prompt,
            contextlib.redirect_stdout(output),
        ):
            code = catch_up.main(list(argv))
        self.prompts = prompt.call_count
        self.slept = sleep.call_count
        text = output.getvalue()
        self.assertNotIn(SECRET, text)
        return code, text

    def changes(self, fake):
        changing = {("env", "set"), ("role", "assignment"), ("deploy", AGENT),
                    ("ai", "agent", "init"), ("ai", "toolbox", "publish"), ("rest", "--method", "post")}
        return [c for c in fake.commands
                if any(tuple(c[1:1 + len(k)]) == k for k in changing)
                and c[1:4] != ("role", "assignment", "list")]

    def test_all_done_passes_without_changes(self):
        fake = Fake()
        code, output = self.run_main(fake)
        self.assertEqual(code, 0)
        self.assertNotIn("[to do]", output)
        self.assertEqual(output.splitlines()[-1], "RESULT: PASS")
        self.assertEqual(self.changes(fake), [])

    def test_dry_run_lists_to_do_steps_and_changes_nothing(self):
        root = {k: v for k, v in LAB04_ROOT.items() if k not in {"MEMORY_STORE_NAME", "AZURE_AI_PROJECT_ID"}}
        fake = Fake(root=root, config=LAB03_4_CONFIG, roles=("monitoring",), web_search=False,
                    deployed_env=TOOLBOX_ENV)
        code, output = self.run_main(fake)
        self.assertEqual(code, 1)
        self.assertIn("[to do] Root azd settings", output)
        self.assertIn("[to do] azure.yaml deploys the Lab 04 folder", output)
        self.assertIn("[to do] Toolbox default version includes web_search", output)
        self.assertIn("[done ] Agent is deployed", output)
        self.assertIn("Dry run: nothing was changed", output)
        self.assertEqual(output.splitlines()[-1], "RESULT: FAIL")
        self.assertEqual(self.changes(fake), [])
        self.assertEqual(self.written, [])
        self.assertEqual(self.prompts, 0)

    def test_apply_with_yes_reaches_lab04_and_is_idempotent(self):
        root = {k: v for k, v in LAB04_ROOT.items() if k not in {"MEMORY_STORE_NAME", "AZURE_AI_PROJECT_ID"}}
        fake = Fake(root=root, config=LAB03_4_CONFIG, roles=("monitoring",), web_search=False,
                    deployed_env=TOOLBOX_ENV)
        code, output = self.run_main(fake, "--apply", "--yes")
        self.assertEqual(code, 0, output)
        self.assertEqual(fake.config, LAB04_CONFIG)
        self.assertIn("foundry", fake.roles)
        self.assertTrue(any(c[1:3] == ("deploy", AGENT) for c in fake.commands))
        self.assertTrue(any(c[1:4] == ("ai", "toolbox", "publish") and c[-1] == "2"
                            for c in fake.commands))
        self.assertEqual(self.slept, 1)
        self.assertEqual(self.prompts, 0)

        fake.commands.clear()
        code, output = self.run_main(fake, "--apply")
        self.assertEqual(code, 0)
        self.assertEqual(self.changes(fake), [])
        self.assertEqual(self.prompts, 0)

    def test_apply_without_yes_asks_and_skips_declined_steps(self):
        fake = Fake(roles=("monitoring",), web_search=False)
        code, output = self.run_main(fake, "--apply", answers=("n", "n"))
        self.assertEqual(code, 1)
        self.assertEqual(self.prompts, 2)
        self.assertIn("Skipped.", output)
        self.assertEqual(self.changes(fake), [])
        self.assertEqual(output.splitlines()[-1], "RESULT: FAIL")

    def test_apply_runs_only_confirmed_steps(self):
        fake = Fake(roles=("monitoring",), web_search=False)
        code, _ = self.run_main(fake, "--apply", "--no-wait", answers=("n", "y"))
        self.assertEqual(code, 1)
        self.assertIn("foundry", fake.roles)
        self.assertFalse(any(c[1:4] == ("ai", "toolbox", "publish") for c in fake.commands))

    def test_local_steps_do_not_ask(self):
        root = {k: v for k, v in LAB04_ROOT.items() if k != "MEMORY_STORE_NAME"}
        fake = Fake(root=root, config=LAB01_CONFIG, deployed_env=TOOLBOX_ENV)
        self.run_main(fake, "--apply", answers=("n",))
        self.assertIn("MEMORY_STORE_NAME: ${MEMORY_STORE_NAME}", fake.config)
        self.assertEqual(fake.root["MEMORY_STORE_NAME"], SETUP["MEMORY_STORE_NAME"])
        self.assertEqual(self.prompts, 1)

    def test_fresh_environment_runs_lab_init_then_deploys(self):
        fake = Fake(root={}, config=None, deployed=False, roles=(), web_search=False)
        with patch.object(catch_up.secrets, "randbelow", return_value=3321):
            code, output = self.run_main(fake, "--apply", "--yes")
        self.assertEqual(code, 0, output)
        init = next(c for c in fake.commands if c[1:4] == ("ai", "agent", "init"))
        self.assertIn(catch_up.INIT_SOURCE, init)
        self.assertIn("--no-prompt", init)
        self.assertEqual(fake.root["LAB_ID"], LAB_ID)
        self.assertEqual(fake.config, LAB04_CONFIG)
        self.assertEqual(fake.roles, {"foundry", "monitoring"})
        self.assertEqual(sum(c[1:3] == ("deploy", AGENT) for c in fake.commands), 1)

    def test_recovers_lab_id_from_existing_azure_yaml(self):
        fake = Fake(root={k: v for k, v in LAB04_ROOT.items() if k != "LAB_ID"})
        self.run_main(fake, "--apply")
        self.assertEqual(fake.root["LAB_ID"], LAB_ID)
        self.assertFalse(any(c[1:4] == ("ai", "agent", "init") for c in fake.commands))

    def test_missing_setup_stops_before_any_step(self):
        fake = Fake(setup={})
        code, output = self.run_main(fake, "--apply", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("azd -C setup-foundry up", output)
        self.assertNotIn("Plan:", output)
        self.assertEqual(self.changes(fake), [])

    def test_unsupported_region_stops(self):
        fake = Fake(setup=SETUP | {"AZURE_LOCATION": "mars"})
        code, output = self.run_main(fake)
        self.assertEqual(code, 1)
        self.assertIn("doesn't support hosted agents", output)

    def test_never_copies_or_prints_the_api_key(self):
        fake = Fake(root={"LAB_ID": LAB_ID}, config=LAB03_3_CONFIG)
        self.run_main(fake, "--apply", "--parity", answers=())
        copied = [c[3] for c in fake.commands if c[1:3] == ("env", "set")]
        self.assertIn("INVENTORY_MCP_URL", copied)
        self.assertNotIn("INVENTORY_API_KEY", copied)
        self.assertFalse(any("INVENTORY_API_KEY" in c for c in fake.commands
                             if c[1:3] == ("env", "get-value")))
        self.assertNotIn("INVENTORY_API_KEY", fake.config)
        with self.assertRaises(ValueError):
            catch_up.State(parity=True).setting("INVENTORY_API_KEY")


class AzureYamlTests(unittest.TestCase):
    def test_transform_matches_lab04_from_each_earlier_lab(self):
        for config in (LAB01_CONFIG, LAB03_3_CONFIG, LAB03_4_CONFIG, LAB04_CONFIG):
            with self.subTest(config=catch_up.service_folder(config, AGENT)):
                updated = catch_up.to_lab04(config, AGENT)
                self.assertEqual(updated, LAB04_CONFIG)
                self.assertEqual(catch_up.to_lab04(updated, AGENT), updated)

    def test_transform_leaves_other_services_alone(self):
        other = "    other-service:\n        project: elsewhere\n"
        updated = catch_up.to_lab04(LAB03_4_CONFIG + other, AGENT)
        self.assertTrue(updated.endswith(other))

    def test_transform_refuses_add_on_and_unknown_folders(self):
        for folder in ("hosted-agent-labs/microsoft-iq/01-web-iq/shopping-assistant", "custom"):
            config = LAB04_CONFIG.replace(catch_up.AGENT_FOLDER, folder)
            self.assertIsNone(catch_up.to_lab04(config, AGENT))


if __name__ == "__main__":
    unittest.main()
