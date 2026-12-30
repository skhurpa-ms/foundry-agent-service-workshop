# Lab 06 - Clean up

**Prerequisite:** You're done with the prompt-agent labs you intended to run.

**About 10 minutes** · **Deletes only your prompt-track resources**

Remove your prompt agent and its learner-owned Toolbox connection, if you
created one. If you want to compare future runs against your Lab 03 baseline,
do that before deleting the agent.

## Before you start

Find your agent name and, if you completed Lab 02.5, the exact Toolbox
connection name you used. In a shared project, check that each carries
your unique `LAB_ID`. Confirm no other learner uses them. Don't delete the
shared project or model deployment, the policy knowledge base or its Search
connection, the Toolbox itself, or any of the three setup connections.

## 1. Delete the agent

In the [Foundry portal](https://ai.azure.com/nextgen), open **Build** >
**Agents**. In the row for your prompt agent, choose **Delete** and review
the confirmation before proceeding. This removes the agent you used for the
lab, including its versions.

**Check:** Your agent no longer appears in the list. Leave other agents in
place, including any you created for the hosted track.

## 2. Delete your Toolbox connection

If you created a Toolbox connection in Lab 02.5, open the project's
**Connected resources** and delete only your `shopping-toolbox-<LAB_ID>`
connection. If you reused someone else's connection, leave it in place.

**Check:** Your resources no longer appear in their lists. The shared
Toolbox and `workshop-search`, `refund-policies-kb`, `inventory-mcp`, and
`inventory-api` connections are still there.

## If you did the Microsoft IQ add-on

Skip this section if you didn't do the
[Microsoft IQ add-on](../microsoft-iq/). Do it after step 1, so no agent
still references what you delete. Delete only names that carry your
`LAB_ID`.

**A. Delete your web search Toolbox and its connection.** From the
repository root, replace `demo` with your `LAB_ID`. Each command asks you to
confirm.

=== "macOS / Linux (bash)"

    ```bash
    lab_id=demo
    endpoint=$(azd env get-value FOUNDRY_PROJECT_ENDPOINT --cwd setup-foundry) &&
      test -n "$endpoint" &&
      azd ai connection delete "street-archive-web-$lab_id" --project-endpoint "$endpoint" &&
      azd ai toolbox delete "street-archive-web-$lab_id" --project-endpoint "$endpoint"
    ```

=== "Windows (PowerShell)"

    ```powershell
    $labId = 'demo'
    $endpoint = azd env get-value FOUNDRY_PROJECT_ENDPOINT --cwd setup-foundry
    if ($LASTEXITCODE -ne 0 -or -not $endpoint) { throw 'FOUNDRY_PROJECT_ENDPOINT is missing.' }
    azd ai connection delete "street-archive-web-$labId" --project-endpoint $endpoint
    if ($LASTEXITCODE -ne 0) { throw 'Connection deletion failed. Stop before deleting the Toolbox.' }
    azd ai toolbox delete "street-archive-web-$labId" --project-endpoint $endpoint
    ```

**B. Delete your Fabric IQ connection.** In **Connected resources**, delete
`fabric-iq-prompt-<LAB_ID>` if you used the azd path. If the portal created
the connection when you added Fabric IQ, delete that one only if your agent
was its sole user. If you aren't sure, leave it.

**C. Delete your data agent.** In the Fabric workspace, delete
`street-archive-orders-<LAB_ID>`. If you also use it in the hosted track,
keep it until you finish there.

**Check:** Your Toolbox, connections, and data agent are gone. Leave the
shared Work IQ connection, the SharePoint site and memos, and the Fabric
workspace and `street_archive` lakehouse. Your facilitator removes those. Your
Work IQ sign-in consent stays with your account; you can revoke it from
[My Apps](https://myapps.microsoft.com) if you want. The add-on's evaluation
dataset and results also stay in the project.

## What cleanup leaves behind

These steps don't delete the Lab 03 dataset or evaluation results, historical
telemetry, your local azd files, or the Lab 05 web chat settings in
`hosted-agent-labs/06-user-interface/.env`. That file still names your deleted
agent; rerun hosted Lab 06 step 2 if you use the web chat again. If you ran shared setup in an environment
that only you use and are done with every track there, review the
[setup teardown steps](../../hosted-agent-labs/08-clean-up/#5-delete-the-setup-resources-your-own-environment-only)
separately. Never tear down a workshop environment that others still use.

## References

- [Workshop setup and shared resources](../../getting-started/03-setting-up-foundry/)
- [Hosted track cleanup](../../hosted-agent-labs/08-clean-up/)

<details>
<summary>Optional: Do this lab with a coding agent</summary>

> Guide me through `prompt-agent-labs/06-clean-up` using the cleanup-lab skill.
> Confirm ownership and wait for my permission before each deletion.

</details>
