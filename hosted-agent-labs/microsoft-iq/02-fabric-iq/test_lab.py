import contextlib
import io
import json
import unittest
from unittest.mock import patch

import connect_fabric_iq
import verify

GOOD_YAML = (
    "    shopping-assistant-test:\n"
    "      env:\n"
    "        FABRIC_IQ_TOOLBOX_NAME: ${FABRIC_IQ_TOOLBOX_NAME}\n"
    f"      project: {verify.AGENT_FOLDER}\n"
)


class VerifyTests(unittest.TestCase):
    def run_verify(self, yaml=GOOD_YAML, toolbox="street-archive-fabric-iq-test",
                   tests_pass=True, shown="{}"):
        def run(*command):
            if command[1:4] == ("env", "get-value", "LAB_ID"):
                return "test"
            if command[1:4] == ("env", "get-value", "FABRIC_IQ_TOOLBOX_NAME"):
                return toolbox
            if command[1:4] == ("ai", "agent", "show"):
                return shown
            self.fail(f"Unexpected command: {command[:4]}")

        output = io.StringIO()
        with (
            patch.object(verify, "run", side_effect=run),
            patch.object(verify, "boundary_tests_pass", return_value=tests_pass),
            patch.object(verify.Path, "read_text", return_value=yaml),
            contextlib.redirect_stdout(output),
        ):
            code = verify.main()
        return code, output.getvalue()

    def test_passes_when_this_folder_is_deployed_with_the_toolbox(self):
        code, output = self.run_verify(shown=json.dumps({"name": "shopping-assistant-test"}))
        self.assertEqual(code, 0, output)
        self.assertTrue(output.rstrip().endswith("RESULT: PASS"))

    def test_fails_without_the_toolbox_setting_or_env_line(self):
        self.assertIn("FAIL: FABRIC_IQ_TOOLBOX_NAME is your",
                      self.run_verify(toolbox=None)[1])
        no_env = GOOD_YAML.replace("        FABRIC_IQ_TOOLBOX_NAME: ${FABRIC_IQ_TOOLBOX_NAME}\n", "")
        self.assertIn("FAIL: azure.yaml passes FABRIC_IQ_TOOLBOX_NAME",
                      self.run_verify(yaml=no_env)[1])

    def test_fails_when_azure_yaml_still_deploys_iq1(self):
        yaml = GOOD_YAML.replace("02-fabric-iq", "01-web-iq")
        self.assertIn("FAIL: azure.yaml points the agent at this lab's folder",
                      self.run_verify(yaml=yaml)[1])


class ConnectTests(unittest.TestCase):
    def test_names_are_scoped_by_lab_id(self):
        self.assertEqual(connect_fabric_iq.names("ab12"), {
            "data_agent": "street-archive-orders-ab12",
            "connection": "fabric-iq-ab12",
            "toolbox": "street-archive-fabric-iq-ab12",
        })

    def test_picks_the_data_agents_hosted_mcp_server(self):
        discovery = {"items": [{"engines": [
            {"endpoints": [{"url": "https://sql.example/endpoint"}], "mcpServers": [
                {"url": "https://api.fabric.microsoft.com/v1/mcp/workspaces/w/dataagents/other/agent",
                 "auth": {"audience": "https://analysis.windows.net/powerbi/api"}},
                {"url": "https://api.fabric.microsoft.com/v1/mcp/workspaces/w/dataagents/A1/agent",
                 "auth": {"audience": "https://analysis.windows.net/powerbi/api"}},
            ], "localMcpServers": [{"command": "npx"}]},
        ]}]}
        url, audience = connect_fabric_iq.pick_server(discovery, "a1")
        self.assertTrue(url.endswith("/dataagents/A1/agent"))
        self.assertEqual(audience, "https://analysis.windows.net/powerbi/api")

    def test_no_server_means_the_data_agent_isnt_published(self):
        self.assertIsNone(connect_fabric_iq.pick_server({"items": []}, "a1"))
        no_audience = {"mcpServers": [{"url": "https://x.example/mcp", "auth": {}}]}
        self.assertIsNone(connect_fabric_iq.pick_server(no_audience, "a1"))

    def test_connection_runs_as_the_user_and_stores_no_secret(self):
        body = connect_fabric_iq.connection_body("https://x.example/mcp", "aud")["properties"]
        self.assertEqual(body["authType"], "UserEntraToken")
        self.assertEqual(body["category"], "RemoteTool")
        self.assertNotIn("credentials", body)

    def test_rerun_reuses_a_matching_version(self):
        tool = {"type": "fabric_iq_preview", "project_connection_id": "c", "server_url": "u"}
        self.assertTrue(connect_fabric_iq.same_tool(tool, "c", "u"))
        self.assertFalse(connect_fabric_iq.same_tool(tool, "c", "other"))


if __name__ == "__main__":
    unittest.main()
