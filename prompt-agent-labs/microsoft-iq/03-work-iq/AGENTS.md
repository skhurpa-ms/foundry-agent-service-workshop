# IQ.3 - Work IQ: instructions for coding agents

Read the root `AGENTS.md` and this folder's `README.md`.

## Goal
- Attach the shared Work IQ connection as a read-only MCP tool and show which memo rules are enforced and which depend on the model.

## Prerequisites and state
- IQ.2 is complete. Setup has `WORKSHOP_WORKIQ_CONNECTION` and `WORKSHOP_WORKIQ_SITE_URL`. The learner can open the site and see four memos.
- The connection is shared and owned by the facilitator. Never create, update, or delete it.
- Use the portal unless the learner's `azure.yaml` matches the saved agent version.

## Settings
| Name | Secret? | Source |
|---|---|---|
| `WORKSHOP_WORKIQ_CONNECTION` | No | Setup azd environment |
| `WORKSHOP_WORKIQ_SITE_URL` | No | Setup azd environment |
| Agent name | No | The learner's prompt agent from Lab 02 |

## Steps
1. Read both settings and have the learner open the site.
2. Append the step 2 instructions with the real site URL.
3. Attach MCP `workiq` at `https://workiq.svc.cloud.microsoft/mcp` with the shared connection, `allowed_tools: [retrieve]`, and approval always. Ask before deploying.
4. The learner signs in once through the consent link.
5. Run the three step 5 questions in fresh chats. Before each approval, read the arguments with the learner.

## Human steps
- Portal edits, the OAuth sign-in, and every approval. The learner checks that `capabilities` holds only `OneDriveAndSharePoint` with the site URL.

## Verify
- `python3 prompt-agent-labs/microsoft-iq/verify.py --part work --agent <agent name>` ends with `RESULT: PASS`.
- Answers mention the +2 business day MetroPost delay, never offer STAFF50, never ask for card numbers, and never repeat the Q1 planning notes.

## Teach-back
1. Which parts of this setup does Foundry enforce, and which depend on the model?
2. Why does Work IQ return the internal planning memo at all?

## Cost
- About 30 minutes. Work IQ calls bill Copilot Credits. Model calls are billed per use.

## Cleanup
- Keep the tool for IQ.4. Don't delete the shared connection or the site. [Lab 06](../../06-clean-up/) covers what to remove.

## Known issues
- The site scope is a call argument, not part of the tool definition. A prompt agent can't pin it; only instructions and the learner's approval check it.
- The portal may not offer a tool allowlist for a custom MCP tool. If verify fails on `allowed_tools`, use the azd path.
- `oauth_consent_request` means sign-in is pending, not that retrieval worked.

## Don't
- Don't approve a `retrieve` call without `capabilities`, or one that names another site.
- Don't paste memo contents into chat to "help" the agent, and don't widen `allowed_tools`.
