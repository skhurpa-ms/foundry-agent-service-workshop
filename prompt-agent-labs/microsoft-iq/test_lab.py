"""Unit tests for verify.py. They run without Azure, azd, or a model."""

import importlib.util
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import verify

ENDPOINT = "https://example.services.ai.azure.com/api/projects/workshop"
CONNECTION = "workiq-shared"

WEB = {"type": "mcp", "server_label": "street-archive-web",
       "server_url": "https://example/toolboxes/street-archive-web-demo/versions/1/mcp?api-version=v1",
       "project_connection_id": "street-archive-web-demo", "require_approval": "always"}
FABRIC = {"type": "fabric_iq_preview", "project_connection_id": "fabric-iq-prompt-demo",
          "require_approval": "always"}
WORK = {"type": "mcp", "server_label": "workiq", "server_url": "https://workiq.svc.cloud.microsoft/mcp",
        "project_connection_id": f"/subscriptions/x/connections/{CONNECTION}",
        "allowed_tools": ["retrieve"], "require_approval": "always"}
TOOLBOX = {"type": "mcp", "server_label": "shopping-assistant-toolbox", "require_approval": "always"}


def definition(*tools: dict) -> dict:
    return {"kind": "prompt", "model": "gpt", "tools": list(tools)}


def failed(results: list[tuple[str, bool]]) -> list[str]:
    return [label for label, ok in results if not ok]


class CheckTests(unittest.TestCase):
    def test_web_passes_with_approved_toolbox_search(self) -> None:
        self.assertEqual(failed(verify.web_checks(definition(WEB))), [])

    def test_web_fails_when_direct_search_remains(self) -> None:
        self.assertEqual(failed(verify.web_checks(definition(WEB, {"type": "web_search"}))),
                         ["The direct web_search tool is removed"])

    def test_web_fails_without_approval(self) -> None:
        tool = {**WEB, "require_approval": "never"}
        self.assertEqual(failed(verify.web_checks(definition(tool))),
                         ["Each web search needs approval"])

    def test_fabric_needs_a_connection(self) -> None:
        tool = {"type": "fabric_iq_preview"}
        self.assertEqual(failed(verify.fabric_checks(definition(tool))),
                         ["The Fabric IQ tool uses a project connection"])

    def test_work_passes_with_full_connection_id(self) -> None:
        self.assertEqual(failed(verify.work_checks(definition(WORK), CONNECTION)), [])

    def test_work_fails_when_all_tools_are_allowed(self) -> None:
        for allowed in (None, [], ["retrieve", "ask"]):
            tool = {**WORK, "allowed_tools": allowed}
            self.assertEqual(failed(verify.work_checks(definition(tool), CONNECTION)),
                             ["Only the read-only retrieve tool is allowed"])

    def test_work_fails_with_another_connection(self) -> None:
        self.assertIn("It uses the shared Work IQ connection",
                      failed(verify.work_checks(definition(WORK), "someone-else")))

    def test_capstone_needs_every_iq(self) -> None:
        full = definition(TOOLBOX, WEB, FABRIC, WORK)
        self.assertEqual(failed(verify.checks_for("capstone", full, CONNECTION)), [])
        missing = definition(WEB, FABRIC, WORK)
        self.assertEqual(failed(verify.checks_for("capstone", missing, CONNECTION)),
                         ["The refund-policy knowledge base or the Toolbox is still attached"])

    def test_dataset_in_repo_is_valid(self) -> None:
        self.assertEqual(failed(verify.dataset_checks()), [])

    def test_dataset_rejects_blank_query(self) -> None:
        path = Path(__file__).with_name("test_blank.jsonl")
        path.write_text('{"query": "STAFF50 planning"}\n{"query": ""}\n', encoding="utf-8")
        try:
            self.assertIn("The capstone dataset has a query on every line",
                          failed(verify.dataset_checks(path)))
        finally:
            path.unlink()


class MainTests(unittest.TestCase):
    def fake_run(self, agent: dict | None):
        def run(*command: str) -> str | None:
            if command[1:3] == ("env", "get-value"):
                return {"FOUNDRY_PROJECT_ENDPOINT": ENDPOINT,
                        "WORKSHOP_WORKIQ_CONNECTION": CONNECTION}.get(command[3])
            if command[1] == "rest":
                return json.dumps(agent) if agent else None
            return None
        return run

    def main(self, agent: dict | None, part: str) -> tuple[int, str]:
        out = io.StringIO()
        with patch.object(verify, "run", self.fake_run(agent)), redirect_stdout(out):
            code = verify.main(["--part", part, "--agent", "shopping-prompt-demo"])
        return code, out.getvalue()

    def test_pass_prints_result(self) -> None:
        agent = {"name": "shopping-prompt-demo",
                 "versions": {"latest": {"definition": definition(WEB)}}}
        code, out = self.main(agent, "web")
        self.assertEqual(code, 0)
        self.assertTrue(out.rstrip().endswith("RESULT: PASS"))

    def test_missing_agent_fails(self) -> None:
        code, out = self.main(None, "work")
        self.assertEqual(code, 1)
        self.assertIn("FAIL: Foundry has the prompt agent shopping-prompt-demo", out)
        self.assertTrue(out.rstrip().endswith("RESULT: FAIL"))

    def test_fabric_prints_approval_note(self) -> None:
        agent = {"versions": {"latest": {"definition": definition(WEB, FABRIC)}}}
        code, out = self.main(agent, "fabric")
        self.assertEqual(code, 0)
        self.assertIn("NOTE: Fabric IQ approval is always.", out)


def load_fabric_endpoint():
    path = Path(__file__).with_name("02-fabric-iq") / "fabric_endpoint.py"
    spec = importlib.util.spec_from_file_location("fabric_endpoint", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FabricEndpointTests(unittest.TestCase):
    item = "1111-2222"
    discovery = {"items": [{"engines": [{"mcpServers": [
        {"url": "https://api.fabric.microsoft.com/v1/mcp/workspaces/w/dataagents/other/agent",
         "auth": {"audience": "https://analysis.windows.net/powerbi/api"}},
        {"url": f"https://api.fabric.microsoft.com/v1/mcp/workspaces/w/dataagents/{item}/agent",
         "auth": {"audience": "https://analysis.windows.net/powerbi/api"}},
    ]}]}]}

    def setUp(self) -> None:
        self.module = load_fabric_endpoint()

    def test_picks_the_server_for_this_data_agent(self) -> None:
        url, audience = self.module.pick_server(self.discovery, self.item)
        self.assertIn(f"/dataagents/{self.item}/", url)
        self.assertEqual(audience, "https://analysis.windows.net/powerbi/api")

    def test_refuses_to_guess_between_servers(self) -> None:
        self.assertIsNone(self.module.pick_server(self.discovery, "missing"))

    def test_main_prints_url_for_named_agent(self) -> None:
        listing = {"value": [{"displayName": "street-archive-orders-demo", "id": self.item}]}

        def run(*command: str) -> str | None:
            if command[0] == "azd":
                return "workspace-id"
            if "dataAgents" in command[5]:
                return json.dumps(listing)
            return json.dumps(self.discovery)

        out = io.StringIO()
        with patch.object(self.module, "run", run), redirect_stdout(out):
            code = self.module.main(["demo"])
        self.assertEqual(code, 0)
        self.assertIn(f"/dataagents/{self.item}/agent", out.getvalue())

    def test_main_fails_without_the_data_agent(self) -> None:
        out = io.StringIO()
        with patch.object(self.module, "run", lambda *c: "w" if c[0] == "azd" else '{"value": []}'), \
                redirect_stdout(out):
            self.assertEqual(self.module.main(["demo"]), 1)


if __name__ == "__main__":
    unittest.main()
