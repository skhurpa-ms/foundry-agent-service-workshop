import csv
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from setup_foundry import microsoft_iq

RECORDS = Path(__file__).resolve().parents[2] / "data" / "synthetic" / "records"


class FakeFabric:
    """Records each request and answers like the Fabric and OneLake APIs."""

    def __init__(self, workspaces=(), lakehouses=(), capacity_state="Active"):
        self.calls = []
        self.workspaces = list(workspaces)
        self.lakehouses = list(lakehouses)
        self.capacity_state = capacity_state

    def __call__(self, method, url, token, data, content_type):
        self.calls.append((method, url.split("?")[0], token, data))
        base = microsoft_iq.FABRIC_API
        if url == f"{base}/capacities":
            return 200, {}, json.dumps({"value": [
                {"id": "cap-guid", "displayName": "fcworkshop", "state": self.capacity_state},
            ]}).encode()
        if url == f"{base}/workspaces" and method == "GET":
            return 200, {}, json.dumps({"value": self.workspaces}).encode()
        if url == f"{base}/workspaces" and method == "POST":
            return 201, {}, json.dumps({"id": "ws-new"}).encode()
        if url.endswith("/lakehouses") and method == "GET":
            return 200, {}, json.dumps({"value": self.lakehouses}).encode()
        if url.endswith("/lakehouses") and method == "POST":
            return 202, {"Location": f"{base}/operations/op1", "Retry-After": "0"}, b""
        if url == f"{base}/operations/op1":
            return 200, {"Location": f"{base}/operations/op1/result"}, b'{"status": "Succeeded"}'
        if url == f"{base}/operations/op1/result":
            return 200, {}, b'{"id": "lh-new"}'
        if url.endswith("/load"):
            return 202, {}, b""
        if url.startswith(microsoft_iq.ONELAKE_DFS):
            return 201 if method == "PUT" else 202, {}, b""
        return 404, {}, b""


def settings(values):
    return lambda name, default=None: values.get(name, default)


class PlanTests(unittest.TestCase):
    def test_fabric_is_off_unless_turned_on(self):
        plan = microsoft_iq.plan_fabric(settings({}))
        self.assertEqual(plan["WORKSHOP_DEPLOY_FABRIC_IQ"], "false")
        self.assertEqual(plan["WORKSHOP_CREATE_FABRIC_CAPACITY"], "false")
        self.assertEqual(microsoft_iq.plan_lines(plan, {}, "swedencentral"), [])

    def test_a_shared_capacity_or_workspace_means_setup_creates_no_capacity(self):
        capacity = (
            "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/rg-shared"
            "/providers/Microsoft.Fabric/capacities/fcshared"
        )
        for extra in (
            {"WORKSHOP_FABRIC_CAPACITY_ID": capacity},
            {"WORKSHOP_FABRIC_WORKSPACE_ID": "00000000-0000-0000-0000-0000000000aa"},
        ):
            plan = microsoft_iq.plan_fabric(settings({"WORKSHOP_DEPLOY_FABRIC_IQ": "true", **extra}))
            self.assertEqual(plan["WORKSHOP_CREATE_FABRIC_CAPACITY"], "false")
            text = "\n".join(microsoft_iq.plan_lines(plan, {}, "swedencentral"))
            self.assertNotIn("bills every hour", text)

    def test_invalid_values_are_rejected_without_echoing_them(self):
        for name, value in (
            ("WORKSHOP_FABRIC_CAPACITY_ID", "/subscriptions/x/secret-looking-value"),
            ("WORKSHOP_FABRIC_WORKSPACE_ID", "not-a-guid"),
        ):
            with self.subTest(name=name), self.assertRaises(ValueError) as raised:
                microsoft_iq.plan_fabric(settings({"WORKSHOP_DEPLOY_FABRIC_IQ": "true", name: value}))
            self.assertNotIn(value, str(raised.exception))

    def test_work_iq_needs_a_sharepoint_site_to_scope_reads(self):
        with self.assertRaises(ValueError):
            microsoft_iq.plan_work_iq(settings({
                "WORKSHOP_WORKIQ_CONNECTION": "work-iq",
                "WORKSHOP_WORKIQ_SITE_URL": "https://example.com/sites/ops",
            }))
        plan = microsoft_iq.plan_work_iq(settings({
            "WORKSHOP_WORKIQ_CONNECTION": "work-iq",
            "WORKSHOP_WORKIQ_SITE_URL": "https://contoso.sharepoint.com/sites/street-archive-ops/",
        }))
        self.assertEqual(
            plan["WORKSHOP_WORKIQ_SITE_URL"],
            "https://contoso.sharepoint.com/sites/street-archive-ops",
        )


class DataTests(unittest.TestCase):
    def test_records_flatten_to_csv_and_drop_nested_fields(self):
        text = microsoft_iq.records_to_csv(
            [
                {"sku": "A", "sizes": ["S", "M"], "price": 10, "meta": {"x": 1}, "ok": True},
                {"sku": "B", "price": None, "parts": [{"n": 1}], "note": "a, \"b\""},
            ],
            drop=("note",),
        )
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[0], ["sku", "sizes", "price", "ok"])
        self.assertEqual(rows[1], ["A", "S;M", "10", "true"])
        self.assertEqual(rows[2], ["B", "", "", ""])

    def test_tables_leave_out_customer_and_payment_records(self):
        files = microsoft_iq.table_files(RECORDS)
        self.assertEqual(set(files), {"orders", "order_items", "shipments", "locations", "products",
                                      "product_variants"})
        everything = "\n".join(files.values()).lower()
        for private in ("email", "phone", "card", "street_address", "customer_id",
                        "tracking_number"):
            header_names = [csv_text.splitlines()[0] for csv_text in files.values()]
            self.assertFalse(any(private in header for header in header_names), private)
        self.assertIn("sa-ord-", everything)


class FabricTests(unittest.TestCase):
    def test_setup_creates_workspace_lakehouse_and_loads_every_table(self):
        fake = FakeFabric()
        fabric = microsoft_iq.Fabric("fabric-token", "storage-token", send=fake, sleep=lambda _: None)
        saved = microsoft_iq.prepare_fabric(
            fabric, capacity_name="fcworkshop", workspace_id=None,
            workspace_name="street-archive-test", records=RECORDS, report=lambda _: None,
        )
        self.assertEqual(saved, {"FABRIC_WORKSPACE_ID": "ws-new", "FABRIC_LAKEHOUSE_ID": "lh-new"})
        posts = [call for call in fake.calls if call[0] == "POST"]
        self.assertIn(("POST", f"{microsoft_iq.FABRIC_API}/workspaces", "fabric-token",
                       json.dumps({"displayName": "street-archive-test",
                                   "capacityId": "cap-guid"}).encode()), posts)
        loads = [call for call in posts if call[1].endswith("/load")]
        self.assertEqual(len(loads), len(microsoft_iq.TABLES) + 1)
        onelake = [call for call in fake.calls if call[1].startswith(microsoft_iq.ONELAKE_DFS)]
        self.assertTrue(onelake)
        self.assertTrue(all(call[2] == "storage-token" for call in onelake))

    def test_rerun_reuses_existing_items(self):
        fake = FakeFabric(
            workspaces=[{"id": "ws-old", "displayName": "street-archive-test"}],
            lakehouses=[{"id": "lh-old", "displayName": microsoft_iq.LAKEHOUSE}],
        )
        fabric = microsoft_iq.Fabric("t", "s", send=fake, sleep=lambda _: None)
        saved = microsoft_iq.prepare_fabric(
            fabric, capacity_name="fcworkshop", workspace_id=None,
            workspace_name="street-archive-test", records=RECORDS, report=lambda _: None,
        )
        self.assertEqual(saved["FABRIC_WORKSPACE_ID"], "ws-old")
        self.assertEqual(saved["FABRIC_LAKEHOUSE_ID"], "lh-old")
        self.assertFalse([c for c in fake.calls if c[0] == "POST" and c[1].endswith(("workspaces", "lakehouses"))])

    def test_a_shared_workspace_skips_the_capacity(self):
        fake = FakeFabric(lakehouses=[{"id": "lh", "displayName": microsoft_iq.LAKEHOUSE}])
        fabric = microsoft_iq.Fabric("t", "s", send=fake, sleep=lambda _: None)
        microsoft_iq.prepare_fabric(
            fabric, capacity_name=None, workspace_id="ws-shared",
            workspace_name="unused", records=RECORDS, report=lambda _: None,
        )
        self.assertFalse([c for c in fake.calls if c[1].endswith("/capacities")])

    def test_a_paused_capacity_stops_with_a_clear_message(self):
        fabric = microsoft_iq.Fabric("t", "s", send=FakeFabric(capacity_state="Paused"))
        with self.assertRaisesRegex(microsoft_iq.FabricError, "isn't active"):
            fabric.capacity_guid("fcworkshop")

    def test_tokens_only_go_to_fabric_hosts(self):
        with self.assertRaisesRegex(microsoft_iq.FabricError, "unexpected host"):
            microsoft_iq._send("GET", "https://example.com/v1", "secret", None, "application/json")
        for lookalike in ("https://onelake.example.com/x", "https://api.fabric.microsoft.com.example.com/",
                          "http://api.fabric.microsoft.com/v1"):
            with self.subTest(url=lookalike), self.assertRaisesRegex(
                    microsoft_iq.FabricError, "unexpected host"):
                microsoft_iq._send("GET", lookalike, "secret", None, "application/json")

    def test_errors_do_not_include_query_strings_or_tokens(self):
        fabric = microsoft_iq.Fabric("secret-token", "s", send=lambda *_: (403, {}, b""))
        with self.assertRaises(microsoft_iq.FabricError) as raised:
            fabric.call("GET", f"{microsoft_iq.FABRIC_API}/workspaces?sig=abc")
        self.assertNotIn("secret-token", str(raised.exception))
        self.assertNotIn("sig=abc", str(raised.exception))


class WorkIqConnectionTests(unittest.TestCase):
    def test_connection_must_target_work_iq_with_delegated_sign_in(self):
        good = {"properties": {"target": microsoft_iq.WORKIQ_MCP_URL, "authType": "OAuth2"}}
        self.assertIsNone(microsoft_iq.check_work_iq_connection(good))
        self.assertIn("doesn't exist", microsoft_iq.check_work_iq_connection(None))
        wrong_target = {"properties": {"target": "https://example.com/mcp", "authType": "OAuth2"}}
        self.assertIn("target", microsoft_iq.check_work_iq_connection(wrong_target))
        app_only = {"properties": {"target": microsoft_iq.WORKIQ_MCP_URL,
                                   "authType": "ProjectManagedIdentity"}}
        self.assertIn("delegated", microsoft_iq.check_work_iq_connection(app_only))

    def test_regions_compare_without_case_or_spaces(self):
        self.assertTrue(microsoft_iq.same_region("Sweden Central", "swedencentral"))
        self.assertFalse(microsoft_iq.same_region("eastus", "swedencentral"))
        self.assertFalse(microsoft_iq.same_region("", ""))


if __name__ == "__main__":
    unittest.main()
