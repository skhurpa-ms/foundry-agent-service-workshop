import contextlib
import io
import json
import unittest
from unittest.mock import patch

import verify


class VerifyTests(unittest.TestCase):
    def run_verify(self, project=verify.AGENT_FOLDER, tests_pass=True, shown="{}"):
        def run(*command):
            if command[1:3] == ("env", "get-value"):
                return "test"
            if command[1:4] == ("ai", "agent", "show"):
                return shown
            self.fail(f"Unexpected command: {command[:4]}")

        output = io.StringIO()
        with (
            patch.object(verify, "run", side_effect=run),
            patch.object(verify, "boundary_tests_pass", return_value=tests_pass),
            patch.object(verify.Path, "read_text", return_value=(
                f"    shopping-assistant-test:\n      project: {project}\n"
            )),
            contextlib.redirect_stdout(output),
        ):
            code = verify.main()
        return code, output.getvalue()

    def test_passes_when_this_folder_is_deployed(self):
        code, output = self.run_verify(shown=json.dumps({"name": "shopping-assistant-test"}))
        self.assertEqual(code, 0)
        self.assertTrue(output.rstrip().endswith("RESULT: PASS"))

    def test_fails_when_azure_yaml_still_deploys_memory(self):
        code, output = self.run_verify(project="hosted-agent-labs/04-memory/shopping-assistant")
        self.assertEqual(code, 1)
        self.assertIn("FAIL: azure.yaml points the agent at this lab's folder", output)

    def test_fails_when_boundary_tests_fail_or_agent_is_missing(self):
        self.assertIn("FAIL: Boundary tests pass", self.run_verify(tests_pass=False)[1])
        self.assertIn("FAIL: Foundry has the agent", self.run_verify(shown=None)[1])


if __name__ == "__main__":
    unittest.main()
