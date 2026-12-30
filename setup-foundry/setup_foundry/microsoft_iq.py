"""Setup for the optional Microsoft IQ add-on.

Everything here is off unless a facilitator turns it on:

- WORKSHOP_DEPLOY_FABRIC_IQ=true prepares Fabric IQ's data: a Fabric capacity (unless
  one is shared), a workspace, a lakehouse, and tables loaded from the synthetic sales
  records. Learners create and publish the data agent in IQ.2.
- WORKSHOP_WORKIQ_CONNECTION names a Work IQ connection that a facilitator created
  once, with the tenant guide. Setup only checks it. It never handles its secret.
"""

import csv
import io
import json
import re
import subprocess
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

FABRIC_API = "https://api.fabric.microsoft.com/v1"
FABRIC_RESOURCE = "https://api.fabric.microsoft.com"
ONELAKE_DFS = "https://onelake.dfs.fabric.microsoft.com"
STORAGE_RESOURCE = "https://storage.azure.com"
WORKIQ_MCP_URL = "https://workiq.svc.cloud.microsoft/mcp"
WORKIQ_AUTH_TYPES = {"OAuth2", "AgentOnBehalfOfUser"}
FABRIC_SKUS = ("F2", "F4", "F8")
LAKEHOUSE = "street_archive"
NONE = "__none__"
SHAREPOINT_SITE = re.compile(r"https://[a-z0-9-]+\.sharepoint\.com/sites/[A-Za-z0-9._-]+/?")
ARM_CAPACITY = re.compile(
    r"/subscriptions/[0-9a-fA-F-]{36}/resourceGroups/[^/]+/providers/"
    r"Microsoft\.Fabric/capacities/[a-z0-9]{3,63}",
    re.IGNORECASE,
)
GUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")

# Tables for the Fabric data agent. It answers questions across many orders, such as
# typical delivery times, so customers, payments, customer IDs, and tracking numbers
# stay out.
TABLES: dict[str, tuple[str, tuple[str, ...]]] = {
    "orders": ("sales/orders.json", ("customer_id",)),
    "order_items": ("sales/order_items.json", ()),
    "shipments": ("sales/shipments.json", ("tracking_number",)),
    "locations": ("inventory/locations.json", ()),
    "products": (
        "inventory/products.json",
        ("description", "protection", "supplied_components", "material_composition",
         "care_instructions", "variants", "image"),
    ),
}


class FabricError(RuntimeError):
    """A Fabric call failed. The message never contains a token."""


def flag(value: str | None, name: str) -> bool:
    value = (value or "false").strip().lower()
    if value not in {"true", "false"}:
        raise ValueError(f"{name} must be true or false.")
    return value == "true"


def plan_fabric(settings: Callable[[str, str], str | None]) -> dict[str, str]:
    """Validate the add-on settings and return the values setup saves.

    Raises ValueError with a message that names the setting, never its value.
    """
    deploy = flag(settings("WORKSHOP_DEPLOY_FABRIC_IQ", "false"), "WORKSHOP_DEPLOY_FABRIC_IQ")
    capacity_id = (settings("WORKSHOP_FABRIC_CAPACITY_ID", NONE) or NONE).strip()
    workspace_id = (settings("WORKSHOP_FABRIC_WORKSPACE_ID", NONE) or NONE).strip()
    sku = (settings("WORKSHOP_FABRIC_CAPACITY_SKU", "F2") or "F2").strip().upper()
    if sku not in FABRIC_SKUS:
        raise ValueError(f"WORKSHOP_FABRIC_CAPACITY_SKU must be one of {', '.join(FABRIC_SKUS)}.")
    if capacity_id != NONE and not ARM_CAPACITY.fullmatch(capacity_id):
        raise ValueError(
            "WORKSHOP_FABRIC_CAPACITY_ID must be a Microsoft.Fabric/capacities resource ID."
        )
    if workspace_id != NONE and not GUID.fullmatch(workspace_id):
        raise ValueError("WORKSHOP_FABRIC_WORKSPACE_ID must be a Fabric workspace ID (a GUID).")
    create = deploy and capacity_id == NONE and workspace_id == NONE
    return {
        "WORKSHOP_DEPLOY_FABRIC_IQ": "true" if deploy else "false",
        "WORKSHOP_CREATE_FABRIC_CAPACITY": "true" if create else "false",
        "WORKSHOP_FABRIC_CAPACITY_SKU": sku,
        "WORKSHOP_FABRIC_CAPACITY_ID": capacity_id,
        "WORKSHOP_FABRIC_WORKSPACE_ID": workspace_id,
    }


def plan_work_iq(settings: Callable[[str, str], str | None]) -> dict[str, str]:
    connection = (settings("WORKSHOP_WORKIQ_CONNECTION", NONE) or NONE).strip()
    site = (settings("WORKSHOP_WORKIQ_SITE_URL", NONE) or NONE).strip()
    if connection == NONE:
        return {}
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", connection):
        raise ValueError("WORKSHOP_WORKIQ_CONNECTION must be a Foundry connection name.")
    if not SHAREPOINT_SITE.fullmatch(site):
        raise ValueError(
            "WORKSHOP_WORKIQ_SITE_URL must be the SharePoint site with the workshop memos, "
            "such as https://contoso.sharepoint.com/sites/street-archive-ops."
        )
    return {"WORKSHOP_WORKIQ_CONNECTION": connection, "WORKSHOP_WORKIQ_SITE_URL": site.rstrip("/")}


def plan_lines(fabric: dict[str, str], work_iq: dict[str, str], location: str) -> list[str]:
    lines = []
    if fabric.get("WORKSHOP_DEPLOY_FABRIC_IQ") == "true":
        if fabric["WORKSHOP_CREATE_FABRIC_CAPACITY"] == "true":
            lines.append(
                f"  Microsoft IQ add-on: Fabric capacity {fabric['WORKSHOP_FABRIC_CAPACITY_SKU']} "
                f"in {location}, with you as its admin. It bills every hour it runs. "
                "Pause it between sessions."
            )
        elif fabric["WORKSHOP_FABRIC_WORKSPACE_ID"] != NONE:
            lines.append("  Microsoft IQ add-on: the Fabric workspace your facilitator shared")
        else:
            lines.append(
                "  Microsoft IQ add-on: the shared Fabric capacity in "
                "WORKSHOP_FABRIC_CAPACITY_ID, which must be in "
                f"{location}. Setup never pauses or deletes it."
            )
        lines.append(
            f"  Fabric workspace items: lakehouse {LAKEHOUSE} with {len(TABLES) + 1} tables of "
            "synthetic order, shipment, product, and location records (no customer or "
            "payment records)"
        )
    if work_iq:
        lines.append(
            "  Microsoft IQ add-on: checks the Work IQ connection "
            f"{work_iq['WORKSHOP_WORKIQ_CONNECTION']}. Setup doesn't create it or read its secret."
        )
    return lines


def records_to_csv(rows: Iterable[dict], drop: Iterable[str] = ()) -> str:
    """Flatten JSON records to CSV for the Fabric Load Table API.

    Lists of scalars are joined with ';'. Nested objects and dropped fields are left out.
    """
    rows = list(rows)
    dropped = set(drop)
    columns: list[str] = []
    for row in rows:
        for key, value in row.items():
            if key in dropped or key in columns or isinstance(value, dict):
                continue
            if isinstance(value, list) and any(isinstance(item, (dict, list)) for item in value):
                continue
            columns.append(key)

    def cell(value: object) -> str:
        if value is None:
            return ""
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, list):
            return ";".join(cell(item) for item in value)
        return str(value)

    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([cell(row.get(column)) for column in columns])
    return out.getvalue()


def variant_rows(products: Iterable[dict]) -> list[dict]:
    """One row per sellable size and colour, so the data agent can answer price questions."""
    rows = []
    for product in products:
        for variant in product.get("variants") or []:
            attributes = variant.get("attributes") or {}
            rows.append({
                "product_id": product.get("product_id"),
                "variant_id": variant.get("variant_id"),
                "sku": variant.get("sku"),
                "color": attributes.get("color"),
                "size": attributes.get("size"),
                "list_price_cents": variant.get("list_price_cents"),
                "price_cents": variant.get("price_cents"),
            })
    return rows


def table_files(records: Path) -> dict[str, str]:
    files = {}
    for table, (path, drop) in TABLES.items():
        rows = json.loads((records / path).read_text(encoding="utf-8"))
        files[table] = records_to_csv(rows, drop)
        if table == "products":
            files["product_variants"] = records_to_csv(variant_rows(rows))
    return files


def same_region(left: str | None, right: str | None) -> bool:
    def normal(value: str | None) -> str:
        return re.sub(r"\s+", "", (value or "")).lower()
    return bool(normal(left)) and normal(left) == normal(right)


def access_token(resource: str, run=subprocess.run, az: str = "az") -> str:
    result = run(
        [az, "account", "get-access-token", "--resource", resource,
         "--query", "accessToken", "--output", "tsv"],
        capture_output=True, text=True, check=False,
    )
    token = (result.stdout or "").strip()
    if result.returncode or not token:
        raise FabricError(f"Could not get a token for {resource}. Run az login.")
    return token


class Fabric:
    """A small Fabric REST client. ``send`` is replaceable for tests."""

    def __init__(self, token: str, storage_token: str, send=None, sleep=time.sleep):
        self.token = token
        self.storage_token = storage_token
        self.send = send or _send
        self.sleep = sleep

    def call(self, method: str, url: str, body: object = None, *, token: str | None = None,
             data: bytes | None = None, content_type: str = "application/json"):
        payload = data if data is not None else (
            json.dumps(body).encode() if body is not None else None
        )
        status, headers, raw = self.send(method, url, token or self.token, payload, content_type)
        if status >= 400:
            raise FabricError(f"{method} {url.split('?')[0]} returned {status}.")
        return status, headers, (json.loads(raw) if raw.strip().startswith(b"{") else None)

    def wait(self, status: int, headers: dict, result):
        """Follow a Fabric long-running operation until it finishes."""
        if status != 202:
            return result
        location = headers.get("location") or headers.get("Location")
        if not location:
            return result
        for _ in range(60):
            self.sleep(int(headers.get("retry-after") or headers.get("Retry-After") or 5))
            status, headers, state = self.call("GET", location)
            phase = (state or {}).get("status", "").lower()
            if phase in {"succeeded", "completed"}:
                result_url = (headers.get("location") or headers.get("Location"))
                if result_url and result_url != location:
                    return self.call("GET", result_url)[2]
                return state
            if phase in {"failed", "cancelled"}:
                raise FabricError("A Fabric operation failed.")
        raise FabricError("A Fabric operation didn't finish in time.")

    def find(self, url: str, name: str) -> dict | None:
        _, _, page = self.call("GET", url)
        for item in (page or {}).get("value", []):
            if item.get("displayName") == name:
                return item
        return None

    def capacity_guid(self, capacity_name: str) -> str:
        found = self.find(f"{FABRIC_API}/capacities", capacity_name)
        if not found:
            raise FabricError(f"Fabric can't see capacity {capacity_name}. Check that you're its admin.")
        if (found.get("state") or "").lower() != "active":
            raise FabricError(f"Fabric capacity {capacity_name} isn't active. Resume it, then rerun.")
        return found["id"]

    def ensure_workspace(self, name: str, capacity: str) -> str:
        found = self.find(f"{FABRIC_API}/workspaces", name)
        if found:
            return found["id"]
        _, _, created = self.call("POST", f"{FABRIC_API}/workspaces",
                                  {"displayName": name, "capacityId": capacity})
        return created["id"]

    def ensure_lakehouse(self, workspace: str) -> str:
        url = f"{FABRIC_API}/workspaces/{workspace}/lakehouses"
        found = self.find(url, LAKEHOUSE)
        if found:
            return found["id"]
        created = self.wait(*self.call("POST", url, {"displayName": LAKEHOUSE}))
        if not (created or {}).get("id"):
            found = self.find(url, LAKEHOUSE)
            if not found:
                raise FabricError("The lakehouse wasn't created.")
            return found["id"]
        return created["id"]

    def upload(self, workspace: str, lakehouse: str, name: str, text: str) -> str:
        path = f"Files/workshop/{quote(name)}"
        url = f"{ONELAKE_DFS}/{workspace}/{lakehouse}/{path}"
        data = text.encode()
        self.call("PUT", f"{url}?resource=file", token=self.storage_token, data=b"")
        self.call("PATCH", f"{url}?action=append&position=0", token=self.storage_token,
                  data=data, content_type="application/octet-stream")
        self.call("PATCH", f"{url}?action=flush&position={len(data)}",
                  token=self.storage_token, data=b"")
        return path

    def load_table(self, workspace: str, lakehouse: str, table: str, path: str) -> None:
        url = f"{FABRIC_API}/workspaces/{workspace}/lakehouses/{lakehouse}/tables/{table}/load"
        body = {
            "relativePath": path, "pathType": "File", "mode": "Overwrite",
            "formatOptions": {"format": "Csv", "header": True, "delimiter": ","},
        }
        self.wait(*self.call("POST", url, body))


TOKEN_HOSTS = frozenset({urlsplit(FABRIC_API).hostname, urlsplit(ONELAKE_DFS).hostname})


class _NoRedirect(HTTPRedirectHandler):
    """Fabric reports long-running work with Location on a 202, never a redirect.

    Refusing redirects keeps the bearer token from following one to another host.
    """

    def redirect_request(self, *args, **kwargs):
        return None


_OPENER = build_opener(_NoRedirect)


def _send(method: str, url: str, token: str, data: bytes | None, content_type: str):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in TOKEN_HOSTS:
        raise FabricError("Refusing to send a token to an unexpected host.")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": content_type}
    request = Request(url, data=data, method=method, headers=headers)  # noqa: S310 - https only
    try:
        with _OPENER.open(request, timeout=120) as response:
            return response.status, dict(response.headers), response.read()
    except HTTPError as error:
        if 300 <= error.code < 400:
            raise FabricError(f"{method} {parts.path} was redirected. Not following it.") from None
        return error.code, dict(error.headers or {}), b""
    except URLError as error:
        raise FabricError(f"{method} {url.split('?')[0]} failed: {error.reason}") from None


def prepare_fabric(fabric: Fabric, *, capacity_name: str | None, workspace_id: str | None,
                   workspace_name: str, records: Path, report=print) -> dict[str, str]:
    """Create or reuse the workspace and lakehouse, then load the tables. Safe to rerun."""
    if workspace_id:
        workspace = workspace_id
        report("Fabric workspace: using the workspace your facilitator shared")
    else:
        if not capacity_name:
            raise FabricError("No Fabric capacity or workspace is configured.")
        workspace = fabric.ensure_workspace(workspace_name, fabric.capacity_guid(capacity_name))
        report(f"Fabric workspace: {workspace_name}")
    lakehouse = fabric.ensure_lakehouse(workspace)
    report(f"Fabric lakehouse: {LAKEHOUSE}")
    for table, text in table_files(records).items():
        path = fabric.upload(workspace, lakehouse, f"{table}.csv", text)
        fabric.load_table(workspace, lakehouse, table, path)
    report(f"Fabric tables: {', '.join([*TABLES, 'product_variants'])}")
    return {"FABRIC_WORKSPACE_ID": workspace, "FABRIC_LAKEHOUSE_ID": lakehouse}


def check_work_iq_connection(connection: dict | None) -> str | None:
    """Return why a Work IQ connection can't be used, or None if it looks right."""
    if not connection:
        return "the connection doesn't exist in this project"
    properties = connection.get("properties") or {}
    if (properties.get("target") or "").rstrip("/") != WORKIQ_MCP_URL:
        return f"its target isn't {WORKIQ_MCP_URL}"
    if properties.get("authType") not in WORKIQ_AUTH_TYPES:
        return "it doesn't use delegated sign-in (OAuth2 or AgentOnBehalfOfUser)"
    return None
