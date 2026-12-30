# IQ.2 - Fabric IQ: instructions for coding agents

Read the root `AGENTS.md` and this folder's `README.md`.

## Goal
- Give the prompt agent the Fabric IQ tool over a published data agent, and teach that Fabric gets questions about many orders, never one customer's order.

## Prerequisites and state
- IQ.1 is complete. Setup has `FABRIC_WORKSPACE_ID`. The learner has a Fabric license and can open the workshop workspace.
- Data agent values live in `hosted-agent-labs/microsoft-iq/02-fabric-iq/data-agent.md`. Link to it; don't copy it.
- Use the portal unless the learner's `azure.yaml` matches the saved agent version.

## Settings
| Name | Secret? | Source |
|---|---|---|
| `FOUNDRY_PROJECT_ENDPOINT`, `FABRIC_WORKSPACE_ID` | No | Setup azd environment |
| `LAB_ID` | No | Learner's unique workshop identifier |
| Data agent MCP URL and audience | No | `fabric_endpoint.py <LAB_ID>` (azd path only) |

## Steps
1. Ask the delivery-time question before Fabric IQ exists. The learner denies any web search.
2. The learner creates and publishes `street-archive-orders-<LAB_ID>` in Fabric. Reuse it if it exists.
3. Append the step 3 instructions. Portal: add Fabric IQ from the OneLake Catalog. azd: run `fabric_endpoint.py`, ask before creating `fabric-iq-prompt-<LAB_ID>`, add the `fabric_iq_preview` tool with approval always, and ask before deploying.
4. Run both step 5 questions in fresh chats and read the traces together.

## Human steps
- All Fabric portal work, publishing, the Foundry portal edits, sign-in or consent prompts, and every approval.

## Verify
- `python3 prompt-agent-labs/microsoft-iq/verify.py --part fabric --agent <agent name>` ends with `RESULT: PASS`.
- The answer is about 4.9 days over 13 shipments, and no Fabric IQ call contains `ORD-1004`.

## Teach-back
1. Why isn't "never list individual orders" in the data agent a control?
2. Whose permissions does Fabric apply when your agent calls it?

## Cost
- About 35 minutes. Fabric capacity bills by the hour while running. Model calls are billed per use.

## Cleanup
- Keep everything for IQ.4. [Lab 06](../../06-clean-up/) removes the connection and the data agent.

## Known issues
- Data agent calls can be slow. Turn on playground background mode with a supported model if a call times out.
- Changes to a data agent need a republish before Fabric IQ sees them.
- The portal may not show an approval setting for Fabric IQ; verify prints it as a note, not a failure.

## Don't
- Don't edit the lakehouse, share the workspace, or grant Fabric access to anyone.
- Don't reuse the hosted track's `fabric-iq-<LAB_ID>` connection name for a different target.
