import contextlib
import io
import json
import unittest
from unittest.mock import patch

import connect_work_iq
import verify

GOOD_YAML = (
    "    shopping-assistant-test:\n"
    "      env:\n"
    "        FABRIC_IQ_TOOLBOX_NAME: ${FABRIC_IQ_TOOLBOX_NAME}\n"
    "        WORK_IQ_TOOLBOX_NAME: ${WORK_IQ_TOOLBOX_NAME}\n"
    "        WORK_IQ_SITE_URL: ${WORK_IQ_SITE_URL}\n"
    f"      project: {verify.AGENT_FOLDER}\n"
)


class VerifyTests(unittest.TestCase):
    def run_verify(self, yaml=GOOD_YAML, toolbox="street-archive-work-iq-test",
                   site="https://contoso.sharepoint.com/sites/ops",
                   tests_pass=True, shown="{}"):
        def run(*command):
            if command[1:4] == ("env", "get-value", "LAB_ID"):
                return "test"
            if command[1:4] == ("env", "get-value", "WORK_IQ_TOOLBOX_NAME"):
                return toolbox
            if command[1:4] == ("env", "get-value", "WORK_IQ_SITE_URL"):
                return site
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
        self.assertIn("FAIL: WORK_IQ_TOOLBOX_NAME is your",
                      self.run_verify(toolbox=None)[1])
        self.assertIn("FAIL: WORK_IQ_SITE_URL is a SharePoint site",
                      self.run_verify(site="http://example.com")[1])
        no_env = GOOD_YAML.replace("        WORK_IQ_SITE_URL: ${WORK_IQ_SITE_URL}\n", "")
        self.assertIn("FAIL: azure.yaml passes WORK_IQ_SITE_URL",
                      self.run_verify(yaml=no_env)[1])

    def test_fails_when_azure_yaml_still_deploys_iq2(self):
        yaml = GOOD_YAML.replace("03-work-iq", "02-fabric-iq")
        self.assertIn("FAIL: azure.yaml points the agent at this lab's folder",
                      self.run_verify(yaml=yaml)[1])


class ConnectTests(unittest.TestCase):
    def test_names_are_scoped_by_lab_id(self):
        self.assertEqual(connect_work_iq.names("ab12"), {"toolbox": "street-archive-work-iq-ab12"})

    def test_accepts_a_delegated_work_iq_connection(self):
        for auth in ("OAuth2", "AgentOnBehalfOfUser"):
            connection = {"id": "/c", "properties": {
                "target": "https://workiq.svc.cloud.microsoft/mcp/", "authType": auth}}
            with self.subTest(auth=auth):
                self.assertIsNone(connect_work_iq.connection_problem(connection))

    def test_rejects_missing_wrong_target_or_shared_identity(self):
        self.assertIn("no connection", connect_work_iq.connection_problem(None))
        wrong = {"id": "/c", "properties": {"target": "https://example.com/mcp",
                                            "authType": "OAuth2"}}
        self.assertIn("Work IQ MCP", connect_work_iq.connection_problem(wrong))
        key = {"id": "/c", "properties": {"target": "https://workiq.svc.cloud.microsoft/mcp",
                                          "authType": "CustomKeys"}}
        self.assertIn("signed-in user", connect_work_iq.connection_problem(key))

    def test_site_must_be_one_sharepoint_site(self):
        self.assertIsNone(connect_work_iq.site_problem(
            "https://contoso.sharepoint.com/sites/street-archive-ops"))
        for bad in ("http://contoso.sharepoint.com/sites/x", "https://example.com/sites/x",
                    "https://contoso.sharepoint.com/"):
            with self.subTest(site=bad):
                self.assertIsNotNone(connect_work_iq.site_problem(bad))

    def test_toolbox_tool_is_read_only_and_rerun_safe(self):
        tool = {"type": "mcp", "project_connection_id": "c",
                "server_url": connect_work_iq.WORK_IQ_MCP, "allowed_tools": ["retrieve"]}
        self.assertTrue(connect_work_iq.same_tool(tool, "c"))
        self.assertFalse(connect_work_iq.same_tool({**tool, "allowed_tools": None}, "c"))
        self.assertFalse(connect_work_iq.same_tool(tool, "other"))


if __name__ == "__main__":
    unittest.main()
