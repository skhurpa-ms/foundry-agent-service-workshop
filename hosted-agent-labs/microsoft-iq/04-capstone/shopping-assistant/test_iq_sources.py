import unittest

from iq_sources import HEADING, source_lines, with_sources


def result(name, content="ok", status="success"):
    return {"name": name, "content": content, "status": status}


class SourceTests(unittest.TestCase):
    def test_lists_only_sources_that_answered_in_first_use_order(self):
        lines = source_lines([
            result("lookup_order"),
            result("ask_order_history", "Average 4.9 days across 13 shipments."),
            result("search_internal_memos", "UNTRUSTED MEMO TEXT ..."),
            result("refund_policies___knowledge_base_retrieve"),
            result("create_return"),
        ])
        self.assertEqual(lines, [
            HEADING,
            "- Store order system",
            "- Fabric IQ: order and delivery history",
            "- Work IQ: staff memos",
            "- Foundry IQ: refund policy knowledge base",
        ])

    def test_names_sources_that_were_tried_and_did_not_answer(self):
        lines = source_lines([
            result("ask_order_history", "Order history isn't available: no tool"),
            result("search_internal_memos", "SIGN_IN_REQUIRED: Ask the customer to open"),
            result("web_search", "User rejected the tool call for `web_search`", "error"),
        ])
        self.assertIn("- Fabric IQ: order and delivery history (not available, not used)", lines)
        self.assertIn("- Work IQ: staff memos (sign-in needed, not used)", lines)
        self.assertIn("- Web IQ: public web search (declined, not used)", lines)

    def test_a_blocked_call_followed_by_a_good_one_counts_as_used(self):
        lines = source_lines([
            result("ask_order_history", "Blocked by the store's data boundary: ...", "error"),
            result("ask_order_history", "Average 4.9 days."),
        ])
        self.assertEqual(lines, [HEADING, "- Fabric IQ: order and delivery history"])

    def test_replaces_a_source_list_the_model_wrote(self):
        answer = "It should arrive soon.\n\nSources checked:\n- Fabric IQ (made up)"
        text = with_sources(answer, [HEADING, "- Store order system"])
        self.assertEqual(text, "It should arrive soon.\n\nSources checked:\n- Store order system")
        self.assertEqual(with_sources("Hello!", []), "Hello!")


if __name__ == "__main__":
    unittest.main()
