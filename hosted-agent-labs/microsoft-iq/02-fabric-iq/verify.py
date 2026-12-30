"""Verify Microsoft IQ part IQ.2: the shopping assistant deploys with Fabric IQ."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LAB = Path(__file__).resolve().parent
AGENT_FOLDER = "hosted-agent-labs/microsoft-iq/02-fabric-iq/shopping-assistant"
AZD = shutil.which("azd") or "azd"


def run(*command: str) -> str | None:
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else None


def boundary_tests_pass() -> bool:
    result = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", str(LAB / "shopping-assistant"),
         "-p", "test_boundary.py"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    return result.returncode == 0


def check(label: str, ok: bool) -> bool:
    print(f"{'PASS' if ok else 'FAIL'}: {label}")
    return ok


def main() -> int:
    results = [check("Boundary tests pass", boundary_tests_pass())]

    lab_id = run(AZD, "env", "get-value", "LAB_ID")
    results.append(check("LAB_ID is set", bool(lab_id)))
    if not lab_id:
        print("RESULT: FAIL")
        return 1
    agent = f"shopping-assistant-{lab_id}"

    toolbox = run(AZD, "env", "get-value", "FABRIC_IQ_TOOLBOX_NAME")
    results.append(check("FABRIC_IQ_TOOLBOX_NAME is your Fabric IQ toolbox",
                         toolbox == f"street-archive-fabric-iq-{lab_id}"))

    config = (ROOT / "azure.yaml").read_text(encoding="utf-8")
    service = config.split(f"    {agent}:\n", 1)[-1].split("\n    shopping-assistant", 1)[0]
    results.append(check("azure.yaml points the agent at this lab's folder",
                         f"project: {AGENT_FOLDER}" in service))
    results.append(check("azure.yaml passes FABRIC_IQ_TOOLBOX_NAME to the agent",
                         "FABRIC_IQ_TOOLBOX_NAME: ${FABRIC_IQ_TOOLBOX_NAME}" in service))

    shown = run(AZD, "ai", "agent", "show", agent, "--output", "json")
    try:
        deployed = json.loads(shown or "")
    except json.JSONDecodeError:
        deployed = None
    results.append(check(f"Foundry has the agent {agent}", isinstance(deployed, dict)))

    passed = all(results)
    print(f"RESULT: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
