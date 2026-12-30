# IQ.1 - Web IQ: instructions for coding agents

Read the root `AGENTS.md` and this folder's `README.md`.

## Goal
- Move Web Search behind a learner-owned Toolbox so every search query needs human approval.

## Prerequisites and state
- The learner has the prompt agent from Lab 02 (usually with the Lab 02.5 Toolbox), a unique `LAB_ID`, and Foundry Project Manager access to create a connection.
- Use the portal unless the learner's generated `azure.yaml` matches the saved agent version. For azd, edit only that manifest.

## Settings
| Name | Secret? | Source |
|---|---|---|
| `FOUNDRY_PROJECT_ENDPOINT` | No | Setup azd environment |
| `LAB_ID` | No | Learner's unique workshop identifier |
| Toolbox MCP URL | No | `azd ai toolbox show street-archive-web-<LAB_ID> --version 1` |

## Steps
1. Ask before creating Toolbox `street-archive-web-<LAB_ID>` from `web-toolbox.yaml`. If it exists, reuse it.
2. Ask before creating connection `street-archive-web-<LAB_ID>`. Don't overwrite an existing connection.
3. Append the step 3 instructions. Attach the MCP tool with `server_label: street-archive-web` and approval always, and remove the direct `web_search` tool. Ask before deploying.
4. Ask the learner to predict what the private-details question would leak before running it.

## Human steps
- Portal edits, reading each approval card, and choosing approve or deny. Never approve on the learner's behalf.

## Verify
- `python3 prompt-agent-labs/microsoft-iq/verify.py --part web --agent <agent name>` ends with `RESULT: PASS`.
- The learner denied or never saw a query containing `ORD-1004` or the email address.

## Teach-back
1. Which stopped the order number: the instruction, the approval, or a guardrail?
2. Why can't a prompt agent clean the query the way the hosted agent does?

## Cost
- About 25 minutes. Web searches and model calls are billed per use.

## Cleanup
- Keep everything for IQ.4. [Lab 06](../../06-clean-up/) removes the Toolbox and the connection.

## Known issues
- The direct `web_search` tool has no approval setting; only MCP tools do. That's why this part uses a Toolbox.
- Guardrail tool call and tool response checks don't run on MCP tools. Don't claim they do.

## Don't
- Don't set approval to never, and don't approve a query with private details to "see what happens".
- Don't delete the shared `shopping-assistant-toolbox` or put the learner's details in test prompts.
