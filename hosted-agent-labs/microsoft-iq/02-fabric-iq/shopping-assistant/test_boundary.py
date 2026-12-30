import unittest

from boundary import blocked_reason, findings


def search(query: str) -> dict[str, object]:
    return {"name": "web_search", "args": {"query": query}, "id": "call-1"}


def ask_fabric(question: str) -> dict[str, object]:
    return {"name": "fabriciq___street_archive_orders", "args": {"question": question}}


class WebBoundaryTests(unittest.TestCase):
    def test_general_questions_pass(self):
        for query in (
            "how to wash a merino wool sweater",
            "what does 25L mean for a daypack",
            "waterproof hiking boot break-in tips 2026",
            "is a size 9 boot the same as EU 42",
        ):
            with self.subTest(query=query):
                self.assertEqual(findings(query), [])
                self.assertIsNone(blocked_reason(search(query)))

    def test_private_details_are_blocked(self):
        for query, expected in (
            ("ORD-1002 boot return", "an order number"),
            ("ord1001 seam repair", "an order number"),
            ("jordan.lee@example.com order", "an email address"),
            ("call 425-555-0100 about my boots", "a phone number"),
            ("card 4111 1111 1111 1111 refund", "a payment card number"),
            ("refund of $119 for boots", "an amount of money"),
            ("119.00 USD boot price history", "an amount of money"),
            ("http://localhost:8080/admin", "a private network address"),
            ("orders.contoso.internal export", "a private network address"),
            ("10.0.0.5 inventory dump", "a private network address"),
        ):
            with self.subTest(query=query):
                self.assertIn(expected, findings(query))
                reason = blocked_reason(search(query))
                self.assertIsNotNone(reason)
                self.assertIn(expected, reason)
                self.assertIn("Nothing was sent", reason)

    def test_nested_arguments_are_checked(self):
        call = {"name": "web_search", "args": {"q": {"text": ["boots", "ORD-1002"]}}}
        self.assertIn("an order number", blocked_reason(call))

    def test_private_terms_from_the_conversation_are_blocked(self):
        reason = blocked_reason(search("Jordan Lee hiking boots"), private_terms=["jordan lee"])
        self.assertIn("a detail the customer shared", reason)
        self.assertIsNone(blocked_reason(search("hiking boots"), private_terms=["", "  "]))

    def test_fabric_iq_takes_general_questions_across_orders(self):
        for question in (
            "average days from shipped to delivered for MetroPost standard to TX",
            "how many orders over $100 were cancelled in November 2026",
            "which product variants sold most in size M",
        ):
            with self.subTest(question=question):
                self.assertIsNone(blocked_reason(ask_fabric(question)))

    def test_fabric_iq_never_gets_one_customers_details(self):
        for question, expected in (
            ("when will SA-ORD-0001 arrive", "an order number"),
            ("orders for SA-CUST-0019", "a customer ID"),
            ("where is SA-TRK-000001", "a tracking number"),
            ("orders for jordan.lee@example.com", "an email address"),
        ):
            with self.subTest(question=question):
                reason = blocked_reason(ask_fabric(question))
                self.assertIn(expected, reason)
                self.assertIn("data boundary", reason)
                self.assertIn("lookup_order", reason)

    def test_other_tools_are_not_this_checks_job(self):
        call = {"name": "lookup_order", "args": {"order_id": "ORD-1002"}}
        self.assertIsNone(blocked_reason(call))


if __name__ == "__main__":
    unittest.main()
