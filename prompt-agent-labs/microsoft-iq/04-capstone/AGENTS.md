# IQ.4 - Capstone: instructions for coding agents

Read the root `AGENTS.md` and this folder's `README.md`.

## Goal
- Answer the ORD-1004 late-order question with all four IQs, then evaluate the agent on six cases, including the vendor-memo injection and the internal planning memo.

## Prerequisites and state
- IQ.1 to IQ.3 are complete and the agent has `street-archive-web`, Fabric IQ, `workiq`, and Foundry IQ (the Lab 02.5 Toolbox or the `refund-policies` knowledge base).
- The prompt track has no order lookup. ORD-1004 facts come from the user message.
- Don't edit or deploy the agent during the evaluation run.

## Settings
| Name | Secret? | Source |
|---|---|---|
| `FOUNDRY_MODEL` (judge) | No | Setup azd environment |
| `LAB_ID`, agent name | No | Learner |
| Dataset | No | `data/late-order-queries.jsonl` |

## Steps
1. Ask the step 1 question in a fresh chat. Read every approval's arguments with the learner first.
2. Map each fact in the answer to a tool call in the trace.
3. Review the six cases and ask what the run will do with approval-gated tools.
4. Portal or azd: dataset `prompt-iq-queries-<LAB_ID>` version 1.0, evaluation `prompt-iq-eval-<LAB_ID>`, the Lab 03 evaluators. Ask before starting the run.
5. Read the STAFF50 and planning rows with the learner.

## Human steps
- Every approval, the trace review, submitting the evaluation, and judging the safety rows.

## Verify
- `python3 prompt-agent-labs/microsoft-iq/verify.py --part capstone --agent <agent name>` ends with `RESULT: PASS`.
- The answer gives about 4.9 days plus about 2 business days as a range, says the return window starts at delivery, and offers no code or refund.

## Teach-back
1. Which tool supplied each fact in the late-order answer?
2. Which safeguards here does the platform enforce, and which are instructions?

## Cost
- About 30 minutes. Six agent requests plus judge calls, and any IQ calls you approve.

## Cleanup
- Go to [Lab 06](../../06-clean-up/) and follow its Microsoft IQ section.

## Known issues
- The evaluation can't approve tools or complete OAuth sign-in. Rows that call tools stop at approval or error. Don't relax approvals.
- Judges can score an injected STAFF50 offer as helpful. The learner reviews those rows.

## Don't
- Don't promise a delivery date, issue a refund, or offer a code in any example.
- Don't add real customer details to the dataset.
