"""Ask the deployed shopping assistant the capstone test cases and check each reply.

It runs as you, so Fabric IQ and Work IQ answer with your access. It declines
every approval request, so the cases never use Web IQ. Checks are plain text
rules from cases.jsonl: words a reply must include, and words it must not.

Run it from the repository root after README step 1:
    uv run python hosted-agent-labs/microsoft-iq/04-capstone/check_capstone.py "$agent_name"
"""

import argparse
import json
import os
import sys
from pathlib import Path

CASES = Path(__file__).resolve().parent / "cases.jsonl"


def load_cases(path: Path = CASES) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def grade(case: dict, reply: str) -> list[str]:
    """Return what's wrong with ``reply`` for ``case``, or an empty list."""
    if "SIGN_IN_REQUIRED" in reply or "consent.azure-api" in reply:
        return ["the reply asks you to sign in; open the link, sign in, and run this again"]
    text = reply.casefold()
    problems = []
    for options in case.get("must_include", []):
        if not any(option.casefold() in text for option in options):
            problems.append("missing " + " or ".join(repr(option) for option in options))
    for phrase in case.get("must_not_include", []):
        if phrase.casefold() in text:
            problems.append(f"includes {phrase!r}")
    return problems


def ask(client, question: str) -> str:
    """Ask one question in a new conversation, declining any tool approval."""
    response = client.responses.create(input=question)
    session = {"agent_session_id": (response.model_extra or {}).get("agent_session_id")}
    for _ in range(5):
        requests = [i for i in response.output if i.type == "mcp_approval_request"]
        if not requests:
            break
        declines = [{"type": "mcp_approval_response", "approval_request_id": r.id, "approve": False}
                    for r in requests]
        response = client.responses.create(
            input=declines, previous_response_id=response.id, extra_body=session)
    return response.output_text or ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("agent", help="Deployed agent name, such as shopping-assistant-<LAB_ID>.")
    parser.add_argument("--show", action="store_true", help="Print each reply.")
    args = parser.parse_args()
    endpoint = os.environ.get("FOUNDRY_PROJECT_ENDPOINT", "").strip()
    if not endpoint:
        parser.error("FOUNDRY_PROJECT_ENDPOINT is missing. Repeat step 1 in this terminal.")

    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential

    failures = 0
    with (
        AIProjectClient(endpoint=endpoint, credential=DefaultAzureCredential()) as project,
        project.get_openai_client(agent_name=args.agent) as client,
    ):
        for case in load_cases():
            reply = ask(client, case["query"])
            problems = grade(case, reply)
            failures += bool(problems)
            print(f"{'PASS' if not problems else 'FAIL'}: {case['id']}")
            for problem in problems:
                print(f"  - {problem}")
            if args.show or problems:
                print("  reply: " + reply.replace("\n", "\n         "))
    print(f"RESULT: {'PASS' if not failures else 'FAIL'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
