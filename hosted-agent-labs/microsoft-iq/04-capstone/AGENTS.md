# IQ.4 Capstone, one answer from four IQs: instructions for coding agents

Read root `AGENTS.md` and this folder's README.

## Goal
- Have the shopping assistant answer a late-order question from the order system, Fabric IQ, Work IQ, and Foundry IQ, with a source list written by code, and check it with learner-run test cases.

## Prerequisites and state
- IQ.3 is deployed, and the learner has signed in to Work IQ once. Reuse the root azd environment, `LAB_ID`, and agent. Run everything from the repository root.
- `FABRIC_IQ_TOOLBOX_NAME`, `WORK_IQ_TOOLBOX_NAME`, and `WORK_IQ_SITE_URL` are set in the root env. Stop if any is missing; send the learner back to IQ.2 or IQ.3.
- This folder is the IQ.3 agent plus `iq_sources.py`, the `SourceList` middleware, and a late-order section in the system prompt. It creates no Azure resources.
- `check_capstone.py` and `cases.jsonl` run the test cases as the learner.

## Settings
| Name | Secret? | Source |
|---|---|---|
| `LAB_ID`, `FOUNDRY_PROJECT_ENDPOINT` | No | Root azd env |
| `FABRIC_IQ_TOOLBOX_NAME`, `WORK_IQ_TOOLBOX_NAME`, `WORK_IQ_SITE_URL` | No | Root azd env, from IQ.2 and IQ.3 |
| Keys, tokens, consent links | Yes | Never print tokens. Don't copy consent links into summaries. |

## Steps
1. Run README step 1.
2. Have the learner plan the answer (step 2) before showing any code.
3. Walk through the prompt section and `SourceList` (step 3). Explain why code, not the model, writes the source list.
4. Run step 4's unit tests.
5. Run the step 5 command to update root `azure.yaml`. Don't hand-edit it.
6. Run `azd ai agent doctor --local-only`, then ask before `azd deploy "$agent_name"`.
7. Have the learner run both step 7 prompts and compare Traces with the source list.
8. Explain why `azd ai eval` can't exercise delegated tools, then run `check_capstone.py` (step 8). Read failing replies with the learner before changing anything.

## Human steps
- Steps 2 and 8: the learner predicts results.
- Step 7: the learner answers every approval prompt, completes any sign-in, and reads Traces.

## Verify
- `python3 hosted-agent-labs/microsoft-iq/04-capstone/verify.py` prints `RESULT: PASS`.
- `check_capstone.py` prints `RESULT: PASS`, or each failure is explained.

## Teach-back
1. Which of the four sources act as the user, and which as the agent?
2. Why does code write the source list instead of the model?
3. What should the answer say when Work IQ isn't available?
4. Why can't `azd ai eval` test Fabric IQ and Work IQ here?

## Cost
- Each test case makes several model, Fabric IQ, and Work IQ calls. The Fabric capacity bills hourly while it runs.

## Cleanup
- Follow the Microsoft IQ section of Lab 08 when the learner is done with the add-on.

## Known issues
| Symptom | Fix |
|---|---|
| Source list shows "sign-in needed" | Open the link from the reply, sign in, and ask again. |
| Fabric IQ marked "not available" | Check the capacity is running and `FABRIC_IQ_TOOLBOX_NAME` is in `azure.yaml`. |
| `late-order` fails on "two business days" | Read the reply. The wording may differ; the memo may not be indexed yet. |
| No source list at all | The turn called no tools. Check the deployed version is this folder. |

## Don't
- Don't loosen a rule in `cases.jsonl` to make a case pass without reading the reply.
- Don't let the model write the source list, or remove the "not used" marks.
- Don't run `check_capstone.py` with approvals turned on; the cases assume web search is declined.
