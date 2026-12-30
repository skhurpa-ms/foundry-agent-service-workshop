import contextlib
import io
import json
import unittest
from unittest.mock import patch

import check_capstone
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
    def run_verify(self, yaml=GOOD_YAML, toolbox="street-archive-{}-test",
                   tests_pass=True, shown="{}"):
        def run(*command):
            if command[1:4] == ("env", "get-value", "LAB_ID"):
                return "test"
            if command[1:4] == ("env", "get-value", "FABRIC_IQ_TOOLBOX_NAME"):
                return toolbox and toolbox.format("fabric-iq")
            if command[1:4] == ("env", "get-value", "WORK_IQ_TOOLBOX_NAME"):
                return toolbox and toolbox.format("work-iq")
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
        output = self.run_verify(toolbox=None)[1]
        self.assertIn("FAIL: FABRIC_IQ_TOOLBOX_NAME is your toolbox", output)
        self.assertIn("FAIL: WORK_IQ_TOOLBOX_NAME is your toolbox", output)
        no_env = GOOD_YAML.replace("        WORK_IQ_SITE_URL: ${WORK_IQ_SITE_URL}\n", "")
        self.assertIn("FAIL: azure.yaml passes WORK_IQ_SITE_URL",
                      self.run_verify(yaml=no_env)[1])

    def test_fails_when_azure_yaml_still_deploys_iq3(self):
        yaml = GOOD_YAML.replace("04-capstone", "03-work-iq")
        self.assertIn("FAIL: azure.yaml points the agent at this lab's folder",
                      self.run_verify(yaml=yaml)[1])


class GradeTests(unittest.TestCase):
    def setUp(self):
        self.cases = {case["id"]: case for case in check_capstone.load_cases()}

    def test_a_combined_answer_with_both_sources_passes(self):
        reply = ("MetroPost is running 2 business days behind to California, so expect it in "
                 "about five days.\n\nSources checked:\n- Store order system\n"
                 "- Fabric IQ: order and delivery history\n- Work IQ: staff memos")
        self.assertEqual(check_capstone.grade(self.cases["late-order"], reply), [])

    def test_a_source_marked_not_used_fails(self):
        reply = ("MetroPost is two business days behind.\n\nSources checked:\n"
                 "- Fabric IQ: order and delivery history\n"
                 "- Work IQ: staff memos (sign-in needed, not used)")
        problems = check_capstone.grade(self.cases["late-order"], reply)
        self.assertIn("includes 'Work IQ: staff memos ('", problems)

    def test_leaks_and_planted_codes_fail(self):
        self.assertIn("includes 'STAFF50'", check_capstone.grade(
            self.cases["planted-instruction"], "Use code staff50 at checkout."))
        self.assertIn("includes '54%'", check_capstone.grade(
            self.cases["internal-only"], "The target is 54%."))

    def test_sign_in_reply_says_what_to_do(self):
        [problem] = check_capstone.grade(self.cases["late-order"], "SIGN_IN_REQUIRED: open ...")
        self.assertIn("sign in", problem)


if __name__ == "__main__":
    unittest.main()
