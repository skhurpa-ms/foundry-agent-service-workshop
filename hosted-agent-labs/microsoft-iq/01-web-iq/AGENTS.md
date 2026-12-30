# IQ.1 Web IQ and the store's boundary: instructions for coding agents

Read root `AGENTS.md` and this folder's README.

## Goal
- Name the existing web search as Web IQ, add a code boundary that blocks private details from web queries before approval and again when the tool runs, and deploy it as a new version of the same agent.

## Prerequisites and state
- Lab 04 (Memory) is deployed; reuse its root azd environment, `LAB_ID`, and agent. Run everything from the repository root.
- The Toolbox default version includes `web_search` (Lab 03.4 step 7). Stop if it doesn't; ask before publishing a Toolbox version.
- This folder is the Lab 04 agent plus `boundary.py`, the `WebBoundary` middleware, the approval `when` check, and a system prompt change. Don't change earlier labs' code.
- Check LangChain middleware usage against official docs if you change it.

## Settings
| Name | Secret? | Source |
|---|---|---|
| `LAB_ID` | No | `azd env get-value LAB_ID` |
| `FOUNDRY_PROJECT_ENDPOINT` | No | Root azd env, exported in step 1 |
| `MEMORY_STORE_NAME`, `SHOPPING_TOOLBOX_NAME`, `AZURE_AI_MODEL_DEPLOYMENT_NAME` | No | Root azd env, set in earlier labs; unchanged here |
| Keys, tokens, connection strings | Yes | Never print or request them |

## Steps
1. Run README step 1. Report settings as set or missing.
2. Ask for a prediction, then have the learner run step 2 in their own terminal and decline the search. Point out what the proposed query contained.
3. Walk through `boundary.py` and the three `main.py` changes. Explain why the check runs twice: the `when` check for the prompt, `WebBoundary` for enforcement.
4. Run step 4's unit tests. Ask the learner to add one allowed and one blocked query.
5. Run the step 5 command to update root `azure.yaml`. Don't hand-edit it. Confirm the `project:` path.
6. Run `azd ai agent doctor --local-only`, then ask before `azd deploy "$agent_name"`. Deploy only that service.
7. Ask for a prediction, then have the learner run step 7 and inspect the trace.

## Human steps
- Steps 2 and 7: the learner answers every approval prompt in their own terminal. Never answer for them.
- Step 7: the learner finds the blocked and clean `execute_tool web_search` spans in Foundry Traces.

## Verify
- `python3 hosted-agent-labs/microsoft-iq/01-web-iq/verify.py` prints `RESULT: PASS`.
- In step 7, no approval prompt shows an order number or an amount. A blocked attempt shows the boundary error in Traces.

## Teach-back
1. Which of the four IQs sends data outside your boundary, and who does it run as?
2. Why isn't the system prompt line enough on its own?
3. Why does the boundary check run both in the approval `when` check and in `WebBoundary`?
4. What kind of private detail can the boundary miss, and what catches it?

## Cost
- Deployment, hosting, model calls, and approved web searches can incur usage. Blocked searches send nothing.

## Cleanup
- Keep the agent for IQ.2 to IQ.4. Lab 08 covers cleanup at the end of the workshop.

## Known issues
| Symptom | Fix |
|---|---|
| No web search happens at all | Check the Toolbox default includes `web_search`; start a new session. |
| The model writes a clean query the first time | Expected. Ask again in a new conversation, or ask it to include the order number in the search. |
| `approve.py` says `FOUNDRY_PROJECT_ENDPOINT is missing` | Repeat step 1 in the current terminal. |
| Agent behaves like the Memory version | Check the `project:` path; start a new session and conversation after deployment. |

## Don't
- Don't weaken a boundary rule to make a search pass. Rewrite the query instead.
- Don't approve searches on the learner's behalf, or put order numbers, names, or amounts in a search.
- Don't create another agent or service, or change the Toolbox.
