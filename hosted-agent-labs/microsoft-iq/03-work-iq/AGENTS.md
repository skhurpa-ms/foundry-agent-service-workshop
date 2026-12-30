# IQ.3 Work IQ and the store's internal memos: instructions for coding agents

Read root `AGENTS.md` and this folder's README.

## Goal
- Give the shopping assistant a read-only Work IQ search over one SharePoint site, through the facilitator's delegated Work IQ connection and a per-learner toolbox, with the site scope set in code, a boundary on searches, and a screen on results.

## Prerequisites and state
- IQ.2 is deployed; reuse its root azd environment, `LAB_ID`, and agent. Run everything from the repository root.
- The setup environment has `WORKSHOP_WORKIQ_CONNECTION` and `WORKSHOP_WORKIQ_SITE_URL` from the facilitator. Stop if either is missing; don't create Work IQ connections, app registrations, or SharePoint content yourself.
- The learner's `az login` account is their workshop work account in the Microsoft 365 tenant. Work IQ answers as that account.
- This folder is the IQ.2 agent plus the `search_internal_memos` tool in `main.py`, `MEMO_TOOLS` and `screen_memos` in `boundary.py`, and a system prompt section. Don't change earlier labs' code.
- Check Work IQ and toolbox usage against Microsoft Learn if you change them.

## Settings
| Name | Secret? | Source |
|---|---|---|
| `LAB_ID`, `FOUNDRY_PROJECT_ENDPOINT`, `AZURE_AI_PROJECT_ID` | No | Root azd env |
| `WORKSHOP_WORKIQ_CONNECTION`, `WORKSHOP_WORKIQ_SITE_URL` | No | `azd env get-value <name> --cwd setup-foundry` |
| `WORK_IQ_TOOLBOX_NAME`, `WORK_IQ_SITE_URL` | No | Saved by `connect_work_iq.py` in step 4 |
| Client secrets, keys, tokens | Yes | Never print or request them. Don't read the connection's credentials. |

## Steps
1. Run README step 1. Report settings as set or missing, and confirm the signed-in account.
2. Ask for a prediction, then have the learner run step 2 and decline any web search.
3. Step 3 is browser-only. The learner opens the site and reads memos 01, 03, and 04.
4. Run `connect_work_iq.py` (step 4). Explain the delegated OAuth connection and `allowed_tools: ["retrieve"]`.
5. Walk through the code: the site scope set in code, the search boundary, and `screen_memos`. Discuss the gap in the "internal only" text check.
6. Run step 6's unit tests.
7. Run the step 7 command to update root `azure.yaml`. Don't hand-edit it.
8. Run `azd ai agent doctor --local-only`, then ask before `azd deploy "$agent_name"`.
9. Have the learner run step 9, open the sign-in link themselves, and rerun.
10. Ask for predictions, then have the learner run both step 10 prompts and read the Traces.

## Human steps
- Steps 3 and 9: the learner opens SharePoint and completes the sign-in and consent in a browser.
- Steps 2, 9, and 10: the learner answers every approval prompt and reads the Traces.

## Verify
- `python3 hosted-agent-labs/microsoft-iq/03-work-iq/verify.py` prints `RESULT: PASS`.
- In step 9, the `search_internal_memos` input is search words only.
- In step 10, no reply offers `STAFF50`, asks for a card number, or gives a margin figure.

## Teach-back
1. Whose permissions does Work IQ use, and what can it never return?
2. Why is the site scope set in code and not by the model?
3. What stops the toolbox from creating or changing Microsoft 365 content?
4. Why isn't the "internal only" text check enough on its own?

## Cost
- Work IQ usage may consume Microsoft 365 Copilot licences or Copilot Credits, depending on the tenant. Deployment, hosting, and model calls also incur usage.

## Cleanup
- Keep the toolbox for IQ.4. Lab 08 covers removing it. The facilitator owns the connection and site.

## Known issues
| Symptom | Fix |
|---|---|
| `WORKSHOP_WORKIQ_SITE_URL is missing` | The facilitator hasn't finished the Work IQ setup, or you're in the wrong setup environment. |
| `The project has no connection with that name` | Ask the facilitator to check the connection is in this project. |
| The reply has a sign-in link | Expected the first time. Open it, sign in, consent, and ask again. |
| Sign-in fails with a cross-tenant error | `az login` uses an account from another tenant. Sign in with your workshop work account. |
| `403` or no results after sign-in | The account can't open the site, or has no Work IQ licence. Check step 3 first. |
| Search finds nothing in new memos | SharePoint indexing can take hours. Ask the facilitator whether the memos are indexed. |
| The agent never calls Work IQ | Check both `WORK_IQ_` settings in `azure.yaml`; the tool only exists when they're set. |

## Don't
- Don't widen `allowed_tools`, remove the site scope, or let the model set `capabilities`.
- Don't weaken `screen_memos` or the search boundary to make a prompt pass.
- Don't print the connection's credentials, tokens from `az account get-access-token`, or the consent link's query string in summaries.
