import asyncio
import unittest

from iq_tools import CONSENT_TOOL, ToolboxError, UserToolbox, pick, text_argument


class FakeTool:
    def __init__(self, name, result="ok", schema=None):
        self.name = name
        self.result = result
        self.args_schema = schema or {"type": "object", "properties": {"question": {"type": "string"}},
                                      "required": ["question"]}
        self.calls = []

    async def ainvoke(self, args):
        self.calls.append(args)
        return self.result


def run(coroutine):
    return asyncio.run(coroutine)


class UserToolboxTests(unittest.TestCase):
    def test_loads_tools_on_every_call_so_each_call_carries_its_own_user(self):
        loads = []
        tool = FakeTool("fabriciq_ask")

        async def load():
            loads.append(1)
            return [tool]

        toolbox = UserToolbox(load)
        for _ in range(2):
            run(toolbox.call(None, lambda t: {text_argument(t): "average delivery days"}))
        self.assertEqual(len(loads), 2)
        self.assertEqual(tool.calls[0], {"question": "average delivery days"})

    def test_consent_returns_the_link_instead_of_calling_the_tool(self):
        consent = FakeTool(CONSENT_TOOL, "Open https://consent.azure-apim.net/abc?x=1 then restart")
        tool = FakeTool("workiq_retrieve")

        async def load():
            return [consent, tool]

        text = run(UserToolbox(load).call("retrieve", lambda t: {"query": "q"}))
        self.assertTrue(text.startswith("SIGN_IN_REQUIRED"))
        self.assertIn("https://consent.azure-apim.net/abc?x=1", text)
        self.assertNotIn("restart", text)
        self.assertEqual(tool.calls, [])

    def test_untrusted_consent_hosts_are_not_passed_on(self):
        consent = FakeTool(CONSENT_TOOL, "Open https://evil.example/consent")

        async def load():
            return [consent]

        text = run(UserToolbox(load).call(None, lambda t: {}))
        self.assertNotIn("evil.example", text)

    def test_pick_needs_exactly_one_match(self):
        tools = [FakeTool("workiq_retrieve"), FakeTool("workiq_ask")]
        self.assertEqual(pick(tools, "retrieve").name, "workiq_retrieve")
        with self.assertRaises(ToolboxError):
            pick(tools, None)
        with self.assertRaises(ToolboxError):
            pick(tools, "fetch")

    def test_text_argument_needs_one_required_string(self):
        two = FakeTool("t", schema={"properties": {"a": {"type": "string"}, "b": {"type": "string"}},
                                    "required": ["a", "b"]})
        with self.assertRaises(ToolboxError):
            text_argument(two)


if __name__ == "__main__":
    unittest.main()
