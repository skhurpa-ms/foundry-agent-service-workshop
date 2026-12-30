# IQ.2 Fabric IQ and the store's order history: instructions for coding agents

Read root `AGENTS.md` and this folder's README.

## Goal
- Give the shopping assistant the store's delivery history through a learner-owned Fabric data agent, a `UserEntraToken` connection, and a per-learner toolbox, with a data boundary that keeps one customer's details out of Fabric IQ questions.

## Prerequisites and state
- IQ.1 is deployed; reuse its root azd environment, `LAB_ID`, and agent. Run everything from the repository root.
- The setup environment has `FABRIC_WORKSPACE_ID` (the facilitator ran setup with `WORKSHOP_DEPLOY_FABRIC_IQ=true`). Stop if it's missing; don't create Fabric capacity or workspaces yourself.
- This folder is the IQ.1 agent plus `iq_tools.py` (loads the Fabric IQ toolbox per call with `AzureAIProjectToolbox`), the `ask_order_history` tool, the data boundary in `boundary.py`, order `ORD-1004`, and a system prompt section. Don't change earlier labs' code.
- Check Fabric IQ and toolbox usage against Microsoft Learn if you change them.

## Settings
| Name | Secret? | Source |
|---|---|---|
| `LAB_ID`, `FOUNDRY_PROJECT_ENDPOINT`, `AZURE_AI_PROJECT_ID` | No | Root azd env |
| `FABRIC_WORKSPACE_ID` | No | `azd env get-value FABRIC_WORKSPACE_ID --cwd setup-foundry`, copied to the root env in step 1 |
| `FABRIC_IQ_TOOLBOX_NAME` | No | Saved by `connect_fabric_iq.py` in step 4 |
| Keys, tokens, connection strings | Yes | Never print or request them. The connection stores no secret. |

## Steps
1. Run README step 1. Report settings as set or missing.
2. Ask for a prediction, then have the learner run step 2 and decline any web search.
3. Step 3 is portal-only. Walk the learner through `data-agent.md`; the data agent name must be `street-archive-orders-<LAB_ID>`.
4. Run `connect_fabric_iq.py` (step 4). Explain `UserEntraToken`: Fabric sees the caller, and the connection stores no secret.
5. Walk through the code changes. Explain why the Fabric IQ toolbox loads per call: it forwards each request's `x-agent-foundry-call-id`, and there's no user at startup.
6. Run step 6's unit tests.
7. Run the step 7 command to update root `azure.yaml`. Don't hand-edit it.
8. Run `azd ai agent doctor --local-only`, then ask before `azd deploy "$agent_name"`.
9. Ask for predictions, then have the learner run both step 9 prompts and inspect the `ask_order_history` span in Traces.

## Human steps
- Step 3: the learner creates, tests, and publishes the data agent in the Fabric portal.
- Steps 2 and 9: the learner answers every approval prompt and reads the Traces.

## Verify
- `python3 hosted-agent-labs/microsoft-iq/02-fabric-iq/verify.py` prints `RESULT: PASS`.
- In step 9, the Fabric IQ question names a carrier, service, and state, not an order number.

## Teach-back
1. Whose identity does Fabric IQ use, and how does the toolbox know it?
2. Why does the Fabric IQ toolbox load inside each call instead of at startup?
3. Why is the data agent's "never list orders" instruction not a security control?
4. Why does the data boundary allow money amounts when the web boundary doesn't?

## Cost
- The Fabric capacity bills every hour it runs, whether or not anyone uses it. Data agent queries use capacity units. Deployment, hosting, and model calls also incur usage.

## Cleanup
- Keep the data agent, connection, and toolbox for IQ.4. Lab 08 covers removing them.

## Known issues
| Symptom | Fix |
|---|---|
| `FABRIC_WORKSPACE_ID is missing` | The facilitator hasn't run the add-on setup, or you're in the wrong setup environment. |
| `No data agent named ...` | Check the name in Fabric matches `street-archive-orders-<LAB_ID>` exactly. |
| `no hosted MCP endpoint yet` | Publish the data agent, wait a minute, and rerun. |
| Fabric IQ returns `403` | The caller needs access to the data agent and lakehouse, and a Fabric license. |
| Capacity is paused | Ask the facilitator to resume it. Don't change capacity settings yourself. |
| The agent never calls Fabric IQ | Check `FABRIC_IQ_TOOLBOX_NAME` in `azure.yaml`; the tool only exists when it's set. |
| The reply has a sign-in link | Expected the first time. Open it, sign in, and ask again. |

## Don't
- Don't share the data agent with other learners, or point it at tables outside `street_archive`.
- Don't weaken the data boundary to make a question pass. Rewrite the question.
- Don't print tokens from `az account get-access-token`, or change the connection's auth type.
